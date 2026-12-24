//! Ordered shared-pass expansion of retained packets. Logical child references
//! remain stable whether they expand to commands or sample a raster texture.
use super::*;

type Clip = (f32,f32,f32,f32);
fn intersect(a: Clip,b: Clip)->Clip {(a.0.max(b.0),a.1.max(b.1),a.2.min(b.2),a.3.min(b.3))}
fn shifted(c:Clip,o:(f32,f32))->Clip {(c.0+o.0,c.1+o.1,c.2+o.0,c.3+o.1)}
fn visible(c:Clip)->bool {c.2>c.0 && c.3>c.1}

impl Packet {
    pub(super) fn empty()->Self {Self {vertices:vec![],indices:vec![],commands:vec![],spans:vec![],looks:vec![]}}
    // Write whole ImDrawVert records so LLVM can add x and y together, leaving UV and color intact.
    fn append_vertices(&mut self, vertices: &[u8], origin: (f32, f32)) {
        self.vertices.reserve(vertices.len());
        self.vertices.extend(vertices.chunks_exact(20).flat_map(|bytes| {
            let mut v: [u8; 20] = bytes.try_into().unwrap();
            let x = f32::from_ne_bytes(v[..4].try_into().unwrap()) + origin.0;
            let y = f32::from_ne_bytes(v[4..8].try_into().unwrap()) + origin.1;
            v[..4].copy_from_slice(&x.to_ne_bytes());
            v[4..8].copy_from_slice(&y.to_ne_bytes());
            v
        }));
    }
    // `packed`: the colour is written in Melty's vertex packing (hdr_color.py,
    // SDR form: sRGB bytes, 7-bit alpha under the SDR bit) for the decoding shader.
    fn quad(&mut self,texture:u32,origin:(f32,f32),size:(f32,f32),clip:Clip,color:(f32,f32,f32,f32),packed:bool) {
        if !visible(clip) {return;}
        let base=(self.vertices.len()/20) as i32;
        let offset=self.indices.len()/4;
        let mut rgba=[color.0,color.1,color.2,color.3].map(|v|(v*255.).round().clamp(0.,255.) as u8);
        if packed {rgba[3]=0x80|(color.3*127.).round().clamp(0.,127.) as u8;}
        for (x,y,u,v) in [(origin.0,origin.1,0_f32,1_f32),
            (origin.0+size.0,origin.1,1.,1.),
            (origin.0+size.0,origin.1+size.1,1.,0.),
            (origin.0,origin.1+size.1,0.,0.)] {
            for value in [x,y,u,v] {self.vertices.extend_from_slice(&value.to_ne_bytes());}
            self.vertices.extend_from_slice(&rgba);
        }
        for index in [0_u32,1,2,0,2,3] {self.indices.extend_from_slice(&index.to_ne_bytes());}
        self.commands.push((texture,6,clip,offset,base));
    }
}
impl TextureCache {
    pub(super) fn flatten(&self,id:u64,origin:(f32,f32),clip:Clip,background:bool)->PyResult<Packet> {
        let mut output=Packet::empty();
        self.expand(id,origin,clip,clip,background,&mut output)?;
        Ok(output)
    }
    // A view drawn as a texture of its own (the cache policy's choice): that texture is the view's
    // rectangle and holds nothing past it. What goes under the view's ground (its rows that are
    // LOOK_GROUND) is written here, before the texture, by the pass that draws it: under the clip
    // of the view around it, and around the rectangle only, since the view's own raster drew the rest.
    pub(super) fn reach(&self,id:u64,origin:(f32,f32),size:(f32,f32),around:Clip,output:&mut Packet) {
        let Some(rows)=self.looks.get(&id) else {return;};
        if !rows.iter().any(|row|row.flags&LOOK_GROUND!=0) {return;}
        let Some(packets)=self.packets.get(&id) else {return;};
        let (left,top,right,bottom)=(origin.0,origin.1,origin.0+size.0,origin.1+size.1);
        let strips=[(around.0,around.1,around.2,top),(around.0,bottom,around.2,around.3),
                    (around.0,top,left,bottom),(right,top,around.2,bottom)];
        for packet in packets {
            for (texture,count,_,offset,base) in &packet.commands {
                if *texture<EFFECT || *count==0 {continue;}
                let row=*texture & !EFFECT;
                if !rows.get(row as usize).is_some_and(|row|row.flags&LOOK_GROUND!=0) {continue;}
                // The vertices this command names, moved to where the view is, and its indices onto them.
                let Some(indices)=packet.indices.get(offset*4..(offset+*count as usize)*4) else {continue;};
                let named=|index:&[u8]|*base as i64+u32::from_ne_bytes(index.try_into().unwrap()) as i64;
                let (Some(first),Some(last))=(indices.chunks_exact(4).map(named).min(),indices.chunks_exact(4).map(named).max()) else {continue;};
                if first<0 {continue;}
                let Some(vertices)=packet.vertices.get(first as usize*20..(last as usize+1)*20) else {continue;};
                let (vertex_base,index_base)=((output.vertices.len()/20) as i32,output.indices.len()/4);
                output.append_vertices(vertices, origin);
                for index in indices.chunks_exact(4) {
                    output.indices.extend_from_slice(&((named(index)-first) as u32).to_ne_bytes());
                }
                for strip in strips {
                    let clip=intersect(around,strip);
                    if !visible(clip) {continue;}
                    output.looks.push((id,row,origin.0,origin.1));
                    output.commands.push((EFFECT|(output.looks.len()-1) as u32,*count,clip,index_base,vertex_base));
                }
            }
        }
    }
    // A view rastered alone (every view a texture of its own: `Toggles.Rust.auto_cache` off). The
    // views it draws are textures of their own size, so the reach of each one's ground is written
    // here for the pass of this view (`whole`: its clip) to draw before that texture: for each of its
    // packets, and last for the children its viewport places, the commands (`reach`) with the
    // command or child each goes before. Empty when no view it draws has such rows.
    pub(super) fn reaches(&self,id:u64,whole:Clip)->Vec<Option<(Packet,Vec<usize>)>> {
        let packets=self.packets.get(&id).map_or(&[][..],|packets|packets.as_slice());
        let mut all=Vec::with_capacity(packets.len()+1);
        for packet in packets {
            let (mut output,mut before)=(Packet::empty(),vec![]);
            for (at,(texture,count,_,offset,base)) in packet.commands.iter().enumerate() {
                if *count==0 || *texture>=EFFECT {continue;}
                let Some(child)=self.references.get(texture) else {continue;};
                let (Some(target),true)=(self.targets.get(child),self.looks.contains_key(child)) else {continue;};
                // Where the view is: the first corner of its quad.
                let Some(index)=packet.indices.get(offset*4..offset*4+4) else {continue;};
                let index=u32::from_ne_bytes(index.try_into().unwrap()) as usize+*base as usize;
                let Some(vertex)=packet.vertices.get(index*20..index*20+8) else {continue;};
                let position=(f32::from_ne_bytes(vertex[0..4].try_into().unwrap()),f32::from_ne_bytes(vertex[4..8].try_into().unwrap()));
                self.reach(*child,position,(target.w as f32,target.h as f32),whole,&mut output);
                before.resize(output.commands.len(),at);
            }
            all.push(if before.is_empty() {None} else {Some((output,before))});
        }
        let (mut output,mut before)=(Packet::empty(),vec![]);
        for (at,(child,x,y,_,_)) in self.children.get(&id).into_iter().flatten().enumerate() {
            let (Some(target),true)=(self.targets.get(child),self.looks.contains_key(child)) else {continue;};
            self.reach(*child,((x+0.5).floor(),(y+0.5).floor()),(target.w as f32,target.h as f32),whole,&mut output);
            before.resize(output.commands.len(),at);
        }
        all.push(if before.is_empty() {None} else {Some((output,before))});
        if all.iter().any(Option::is_some) {all} else {Vec::new()}
    }
    // `around`: the clip of the view this one is drawn in, before the rectangle it was given there.
    fn expand(&self,id:u64,origin:(f32,f32),clip:Clip,around:Clip,background:bool,output:&mut Packet)->PyResult<()> {
        let target=self.targets.get(&id).ok_or_else(||PyRuntimeError::new_err("missing retained reference"))?;
        let size=(target.w as f32,target.h as f32);
        // A cached texture covers the layout only. Replay overflowing children
        // into the nearest containing pass without stretching the texture.
        let overflow = self.overflow.get(&id);
        let clip = if let Some(bounds) = overflow {
            intersect(around, shifted(*bounds, origin))
        } else {
            intersect(clip,(origin.0,origin.1,origin.0+size.0,origin.1+size.1))
        };
        if !visible(clip) {return Ok(());}
        let start=output.commands.len();
        if background {
            if target.fbo!=0 && overflow.is_none() {
                self.reach(id,origin,size,around,output);
                output.quad(target.tex,origin,size,clip,(1.,1.,1.,1.),self.packed);
                output.spans.push((id,start,output.commands.len()));
                return Ok(());
            }
            let color=self.backgrounds.get(&id).copied().unwrap_or((0.,0.,0.,0.));
            if color.3>0. {output.quad(0,origin,size,clip,color,self.packed);}
        }
        for packet in self.packets.get(&id).ok_or_else(||PyRuntimeError::new_err("missing command packet"))? {
            let vertex_base=(output.vertices.len()/20) as i32;
            let index_base=output.indices.len()/4;
            output.append_vertices(&packet.vertices, origin);
            output.indices.extend_from_slice(&packet.indices);
            let view=clip;
            for (texture,count,local_clip,offset,base) in &packet.commands {
                if *texture>=EFFECT {
                    // An effect command keeps its row, by the view it is of and where that view is in the
                    // pass. What goes under the view's own ground is not cut at the view's edge: it is
                    // drawn under the clip of the view around it.
                    let row=*texture & !EFFECT;
                    let ground=self.looks.get(&id).and_then(|rows|rows.get(row as usize)).is_some_and(|row|row.flags&LOOK_GROUND!=0);
                    let clip=if ground {around} else {intersect(clip,shifted(*local_clip,origin))};
                    if !visible(clip) || *count==0 {continue;}
                    output.looks.push((id,row,origin.0,origin.1));
                    output.commands.push((EFFECT|(output.looks.len()-1) as u32,*count,clip,index_base+offset,vertex_base+base));
                    continue;
                }
                let clip=intersect(clip,shifted(*local_clip,origin));
                if *count==0 {continue;}
                if let Some(child)=self.references.get(texture) {
                    if !visible(clip) && !self.overflow.contains_key(child) {continue;}
                    if *count!=6 {return Err(PyRuntimeError::new_err("retained child requires one framework image quad"));}
                    let index=u32::from_ne_bytes(packet.indices[offset*4..offset*4+4].try_into().unwrap()) as usize+*base as usize;
                    let vertex=packet.vertices.get(index*20..index*20+20).ok_or_else(||PyRuntimeError::new_err("invalid retained child vertex"))?;
                    let position=(f32::from_ne_bytes(vertex[0..4].try_into().unwrap())+origin.0,
                                  f32::from_ne_bytes(vertex[4..8].try_into().unwrap())+origin.1);
                    self.expand(*child,position,clip,view,true,output)?;
                } else if visible(clip) {
                    output.commands.push((*texture,*count,clip,index_base+offset,vertex_base+base));
                }
            }
        }
        if let Some(children)=self.children.get(&id) {
            for (child,x,y,w,h) in children {
                let position=(origin.0+(x+0.5).floor(),origin.1+(y+0.5).floor());
                let bounds=(position.0,position.1,origin.0+(x+w+0.5).floor(),origin.1+(y+h+0.5).floor());
                self.expand(*child,position,intersect(clip,bounds),clip,true,output)?;
            }
        }
        if output.commands.len()>start {output.spans.push((id,start,output.commands.len()));}
        Ok(())
    }
}
