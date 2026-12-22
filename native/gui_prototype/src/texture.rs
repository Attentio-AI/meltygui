//! Throwaway desktop OpenGL command replay. No framebuffer snapshots or masks.
//! The bridge copies finalized ImGui buffers; all GPU upload/replay is native.
#[path = "calibration.rs"]
mod calibration;
use calibration::Sampler;
use crate::hash::{Map as HashMap, Set as HashSet};
#[path = "shared_replay.rs"]
mod shared_replay;
use pyo3::exceptions::PyRuntimeError;
use pyo3::prelude::*;
use pyo3::types::PyBytes;
use std::{
    collections::VecDeque,
    ffi::{c_void, CString},
    ptr,
};

#[link(name = "GL")]
extern "C" {
    fn glGetIntegerv(p: u32, v: *mut i32);
    fn glGetFloatv(p: u32, v: *mut f32);
    fn glGetBooleanv(p: u32, v: *mut u8);
    fn glIsEnabled(p: u32) -> u8;
    fn glEnable(p: u32);
    fn glDisable(p: u32);
    fn glGenTextures(n: i32, p: *mut u32);
    fn glDeleteTextures(n: i32, p: *const u32);
    fn glBindTexture(t: u32, p: u32);
    fn glActiveTexture(p: u32);
    fn glBindSampler(unit: u32, s: u32);
    fn glTexImage2D(
        t: u32,
        l: i32,
        i: i32,
        w: i32,
        h: i32,
        b: i32,
        f: u32,
        k: u32,
        d: *const c_void,
    );
    fn glTexParameteri(t: u32, p: u32, v: i32);
    fn glGenFramebuffers(n: i32, p: *mut u32);
    fn glDeleteFramebuffers(n: i32, p: *const u32);
    fn glBindFramebuffer(t: u32, p: u32);
    fn glFramebufferTexture2D(t: u32, a: u32, tt: u32, tex: u32, l: i32);
    fn glCheckFramebufferStatus(t: u32) -> u32;
    fn glGenVertexArrays(n: i32, p: *mut u32);
    fn glDeleteVertexArrays(n: i32, p: *const u32);
    fn glBindVertexArray(p: u32);
    fn glGenBuffers(n: i32, p: *mut u32);
    fn glDeleteBuffers(n: i32, p: *const u32);
    fn glBindBuffer(t: u32, p: u32);
    fn glBufferData(t: u32, s: isize, d: *const c_void, u: u32);
    fn glEnableVertexAttribArray(i: u32);
    fn glVertexAttribPointer(i: u32, s: i32, t: u32, n: u8, stride: i32, p: *const c_void);
    fn glCreateShader(k: u32) -> u32;
    fn glShaderSource(s: u32, n: i32, p: *const *const i8, l: *const i32);
    fn glCompileShader(s: u32);
    fn glGetShaderiv(s: u32, p: u32, v: *mut i32);
    fn glGetShaderInfoLog(s: u32, n: i32, l: *mut i32, p: *mut i8);
    fn glDeleteShader(s: u32);
    fn glCreateProgram() -> u32;
    fn glAttachShader(p: u32, s: u32);
    fn glLinkProgram(p: u32);
    fn glGetProgramiv(s: u32, p: u32, v: *mut i32);
    fn glGetProgramInfoLog(s: u32, n: i32, l: *mut i32, p: *mut i8);
    fn glDeleteProgram(p: u32);
    fn glUseProgram(p: u32);
    fn glGetUniformLocation(p: u32, n: *const i8) -> i32;
    fn glUniform2f(l: i32, x: f32, y: f32);
    fn glUniform1f(l: i32, x: f32);
    fn glUniform3f(l: i32, x: f32, y: f32, z: f32);
    fn glUniform4f(l: i32, x: f32, y: f32, z: f32, w: f32);
    fn glCopyTexSubImage2D(target: u32, level: i32, xoffset: i32, yoffset: i32, x: i32, y: i32, width: i32, height: i32);
    fn glUniformMatrix3fv(l: i32, count: i32, transpose: u8, value: *const f32);
    fn glUniform1i(l: i32, x: i32);
    fn glViewport(x: i32, y: i32, w: i32, h: i32);
    fn glScissor(x: i32, y: i32, w: i32, h: i32);
    fn glBlendEquationSeparate(r: u32, a: u32);
    fn glBlendFuncSeparate(sr: u32, dr: u32, sa: u32, da: u32);
    fn glColorMask(r: u8, g: u8, b: u8, a: u8);
    fn glClearColor(r: f32, g: f32, b: f32, a: f32);
    fn glClear(m: u32);
    fn glDrawElementsBaseVertex(m: u32, n: i32, t: u32, p: *const c_void, b: i32);
}
const TEX: u32 = 0x0DE1;
const FB: u32 = 0x8D40;
const ARRAY: u32 = 0x8892;
const ELEMENT: u32 = 0x8893;
unsafe fn integer(p: u32) -> i32 {
    let mut v = 0;
    glGetIntegerv(p, &mut v);
    v
}
struct Guard {
    ints: Vec<(u32, i32)>,
    viewport: [i32; 4],
    scissor: [i32; 4],
    color: [f32; 4],
    mask: [u8; 4],
    enabled: Vec<(u32, bool)>,
    tex0: i32,
    sampler0: i32,
}
impl Guard {
    unsafe fn new() -> Self {
        let ints = [
            0x8CA6, 0x8CAA, 0x8B8D, 0x85B5, 0x8894, 0x84E0, 0x80C9, 0x80C8, 0x80CB, 0x80CA, 0x8009,
            0x883D,
        ]
        .iter()
        .map(|p| (*p, integer(*p)))
        .collect();
        let mut s = Self {
            ints,
            viewport: [0; 4],
            scissor: [0; 4],
            color: [0.; 4],
            mask: [0; 4],
            enabled: vec![],
            tex0: 0,
            sampler0: 0,
        };
        glGetIntegerv(0x0BA2, s.viewport.as_mut_ptr());
        glGetIntegerv(0x0C10, s.scissor.as_mut_ptr());
        glGetFloatv(0x0C22, s.color.as_mut_ptr());
        glGetBooleanv(0x0C23, s.mask.as_mut_ptr());
        s.enabled = [0x0BE2, 0x0C11, 0x0B71, 0x0B44, 0x0B90, 0x8DB9]
            .iter()
            .map(|p| (*p, glIsEnabled(*p) != 0))
            .collect();
        glActiveTexture(0x84C0);
        s.tex0 = integer(0x8069);
        s.sampler0 = integer(0x8919);
        s
    }
    fn get(&self, p: u32) -> u32 {
        self.ints.iter().find(|x| x.0 == p).unwrap().1 as u32
    }
}
impl Drop for Guard {
    fn drop(&mut self) {
        unsafe {
            glBindFramebuffer(0x8CA9, self.get(0x8CA6));
            glBindFramebuffer(0x8CA8, self.get(0x8CAA));
            glUseProgram(self.get(0x8B8D));
            glBindVertexArray(self.get(0x85B5));
            glBindBuffer(ARRAY, self.get(0x8894));
            glBindTexture(TEX, self.tex0 as u32);
            glBindSampler(0, self.sampler0 as u32);
            glActiveTexture(self.get(0x84E0));
            glViewport(
                self.viewport[0],
                self.viewport[1],
                self.viewport[2],
                self.viewport[3],
            );
            glScissor(
                self.scissor[0],
                self.scissor[1],
                self.scissor[2],
                self.scissor[3],
            );
            glClearColor(self.color[0], self.color[1], self.color[2], self.color[3]);
            glColorMask(self.mask[0], self.mask[1], self.mask[2], self.mask[3]);
            glBlendEquationSeparate(self.get(0x8009), self.get(0x883D));
            glBlendFuncSeparate(
                self.get(0x80C9),
                self.get(0x80C8),
                self.get(0x80CB),
                self.get(0x80CA),
            );
            for (p, on) in &self.enabled {
                if *on {
                    glEnable(*p)
                } else {
                    glDisable(*p)
                }
            }
        }
    }
}

struct Target {
    tex: u32,
    fbo: u32,
    w: i32,
    h: i32,
}
impl Target {
    unsafe fn new(w: i32, h: i32, format: u32) -> PyResult<Self> {
        let mut t = Self {
            tex: 0,
            fbo: 0,
            w,
            h,
        };
        glGenTextures(1, &mut t.tex);
        glBindTexture(TEX, t.tex);
        glTexImage2D(TEX, 0, format as i32, w, h, 0, 0x1908, 0x1401, ptr::null());
        for p in [0x2801, 0x2800] {
            glTexParameteri(TEX, p, 0x2601);
        }
        for p in [0x2802, 0x2803] {
            glTexParameteri(TEX, p, 0x812F);
        }
        glGenFramebuffers(1, &mut t.fbo);
        glBindFramebuffer(FB, t.fbo);
        glFramebufferTexture2D(FB, 0x8CE0, TEX, t.tex, 0);
        if glCheckFramebufferStatus(FB) != 0x8CD5 {
            t.delete();
            return Err(PyRuntimeError::new_err(
                "prototype capture framebuffer incomplete",
            ));
        }
        Ok(t)
    }
    unsafe fn delete(&self) {
        glDeleteFramebuffers(1, &self.fbo);
        glDeleteTextures(1, &self.tex);
    }
}
// Texture, element count, clip rectangle, index offset, vertex offset.
type Command = (u32, i32, (f32, f32, f32, f32), usize, i32);
// Command, vertex and index buffer addresses and element counts of one ImDrawList.
pub(crate) type DrawBuffers = (usize, usize, usize, usize, usize, usize);
// Dear ImGui 1.82 ImDrawCmd. Texture IDs are borrowed Python objects in this binding.
#[repr(C)]
struct DrawCmd {
    clip: [f32; 4],
    texture: *mut pyo3::ffi::PyObject,
    vtx_offset: u32,
    idx_offset: u32,
    elem_count: u32,
    callback: *const c_void,
    callback_data: *const c_void,
}
struct Packet {
    vertices: Vec<u8>,
    indices: Vec<u8>,
    commands: Vec<Command>,
    spans: Vec<(u64,usize,usize)>,
    // The effect commands of a flattened pass (shared_replay.rs): the view each is of, its row
    // there, and where that view is in the pass. Such a command's texture is EFFECT | its place here.
    looks: Vec<(u64, u32, f32, f32)>,
}

// Effects (MeltyGUI: core/styling/effect.py). The binding writes a level under effects as a draw
// command of its own whose texture is the address of a row with the low bit set (meltygui-imgui:
// relative_style.h, LookRow). `capture` copies the row and keeps the command with the texture
// EFFECT | the row's place among the view's rows; the replay draws such a command with the
// row's program instead of the pass's own.
// Levers: the program a body is assembled into is effect.py's; what a program is handed each time
// it draws (the shape, the pointer, the time, what is behind) is `draw_look` below.
const EFFECT: u32 = 0xFF00_0000;
const LOOK_VALUES: usize = 32;
const LOOK_UNDER: u32 = 1;      // drawn under the shape, out to its reach: nothing is drawn when its program is broken
const LOOK_GROUND: u32 = 2;     // of the view's own ground: under the clip of the view around it
#[repr(C)]
#[derive(Clone, Copy, Default)]
struct LookRow {
    program: u32,
    flags: u32,
    count: u32,
    index: u32,
    rect: [f32; 4],
    radii: [f32; 4],
    reach: f32,
    values: [f32; LOOK_VALUES],
}
struct LookProgram {
    id: u32,
    size: i32, melty: i32, hdr: i32, wide: i32,
    rect: i32, corners: i32, pass: i32, pointer: i32, time: i32,
    values: Vec<(i32, usize)>,
    backdrop: i32,
    // Experiment (glass-replay): the layers under a floating window (`compose_under`).
    underlay: i32, underlay_map: i32, underlaid: i32,
}
// The pass's vertex stage with the position handed on: a body's `p` is pixels of the pass.
const VERTEX_LOOK: &str = "#version 330 core
layout(location=0) in vec2 pos;layout(location=1) in vec2 uv;layout(location=2) in vec4 col;
uniform vec2 size;uniform int melty;uniform vec2 hdr;uniform mat3 wide;
out vec2 Pos;out vec4 Color;
vec3 lin(vec3 c){return mix(c/12.92,pow((c+0.055)/1.055,vec3(2.4)),step(0.04045,c));}
vec4 decode(vec4 c){
  float abyte=c.a*255.0;bool sdr=abyte>=127.5;float alpha=(sdr?abyte-128.0:abyte)/127.0;vec3 rgb;
  if(sdr){rgb=lin(c.rgb);}else{vec3 code=c.rgb*255.0;
    vec3 v=hdr.x*exp2(hdr.y*((code-1.0)/254.0-1.0));v*=step(0.5,code);rgb=wide*v;}
  return vec4(rgb*alpha,alpha);}
void main(){Pos=pos;Color=melty==1?decode(col):vec4(col.rgb*col.a,col.a);
  gl_Position=vec4(pos.x/size.x*2.-1.,1.-pos.y/size.y*2.,0.,1.);}";
// What stays as it is from one effect command of a pass to the next (`draw_look`): the effect
// program that is current (None: the pass's own), so a run of commands of one program sets it and
// what it is given once; for a pass with a program that reads what is behind its shapes (`behind`),
// the part of the pass drawn since that was last copied (left, bottom, right, top in GL pixels:
// only it is copied again), and the host's texture and sampler of the second unit, which holds the
// copy until the pass ends (`leave_looks`).
struct LookPass {
    program: Option<u32>,
    behind: bool,
    dirty: (i32, i32, i32, i32),
    unit: Option<(i32, i32)>,
    // Experiment (glass-replay): the pass is a floating window's, with the layers under it on the
    // third unit: the margin around the pass in that texture, and the texture's size.
    under: Option<(f32, f32, f32, f32)>,
}
impl LookPass {
    // A pass begins with all of it to copy: the clear is what is behind its first shape.
    fn new(behind: bool, w: i32, h: i32) -> Self { Self { program: None, behind, dirty: (0, 0, w, h), unit: None, under: None } }
    // A command drew in this scissor rectangle (x, y from the bottom, width, height).
    fn drew(&mut self, x: i32, y: i32, w: i32, h: i32) {
        let d = self.dirty;
        self.dirty = if d.2 <= d.0 || d.3 <= d.1 { (x, y, x + w, y + h) }
                     else { (d.0.min(x), d.1.min(y), d.2.max(x + w), d.3.max(y + h)) };
    }
}
/// Say something to the host's stderr, where a test and a log both read it.
fn say(message: &str) {
    Python::with_gil(|py| {
        if let Ok(stream) = py.import("sys").and_then(|sys| sys.getattr("stderr")) {
            let _ = stream.call_method1("write", (message,));
        }
    });
}

#[derive(Default)]
struct Workload {
    refreshes: u64,
    presentations: u64,
    last_refresh_presentation: u64,
    payload_bytes: usize,
    commands: usize,
    epoch: u64,
}

#[pyclass(unsendable)]
pub struct TextureCache {
    program: u32,
    vao: u32,
    vbo: u32,
    ebo: u32,
    size_loc: i32,
    resolve_loc: i32,
    targets: HashMap<u64, Target>,
    packets: HashMap<u64, Vec<Packet>>,
    children: HashMap<u64, Vec<(u64,f32,f32,f32,f32)>>,
    references: HashMap<u32, u64>,
    backgrounds: HashMap<u64, (f32,f32,f32,f32)>,
    shared: bool,
    workloads: HashMap<u64, Workload>,
    replay_epoch: u64,
    policy_pending: HashSet<u64>,
    policy_queue: VecDeque<u64>,
    scratch: Vec<Target>,
    scratch_allocations: u64,
    renders: u64,
    uploads: u64,
    budget: usize,
    sampler: Sampler,
    // Melty colour pipeline (melty_colors): packed HDR vertex colours decoded
    // to linear light, glyph coverage gamma, and the target pixel format.
    format: u32,
    packed: bool,
    hdr: (f32, f32),
    wide: [f32; 9],
    gamma: f32,
    atlas: u32,
    tap: f32,
    packed_loc: i32,
    hdr_loc: i32,
    wide_loc: i32,
    gamma_loc: i32,
    atlas_loc: i32,
    tap_loc: i32,
    // Effects: each view's rows, the programs by the host's number (None: it does not compile, said
    // once), the copy of a pass that a program reads as what is behind a shape, the pointer in each
    // view that has an effect which reads it, and when the clock of `time` started.
    looks: HashMap<u64, Vec<LookRow>>,
    look_programs: HashMap<u32, Option<LookProgram>>,
    look_vertex: u32,
    backdrop: Option<Target>,
    // Experiment (glass-replay): the layers under each floating window whose effect reads `behind`
    // (`underlay`: the margin, then each layer with where it is in the window and the part of it
    // that shows), and the texture they are composed into (`compose_under`).
    underlays: HashMap<u64, (i32, Vec<(u64, f32, f32, (f32, f32, f32, f32))>)>,
    unders: HashMap<u64, Target>,
    pointers: HashMap<u64, (f32, f32)>,
    started: std::time::Instant,
}

// Lever: the colour decode mirrors hdr_color.GLSL_DECODE and the host
// renderer's fragment stage (overlay_renderer.py), subpixel text included:
// `tap` is one atlas texel (3 per screen pixel), so the texels at -1 / 0 / +1
// are the coverage of the left / middle / right stripe; negative mirrors them
// (BGR), 0 is grayscale. Dual-source blending applies `Cov` per channel:
//   dst.rgb = Out.rgb * Cov.rgb + dst.rgb * (1 - Cov.rgb)
// which is plain alpha blending for everything that is not a glyph. A
// raster's alpha is the mean stripe coverage: exact over what the raster
// itself painted under the text, an approximation (stripes on the text
// colour, mean coverage on the backdrop) where it is transparent there.
// A glyph that is not one atlas row a pixel is scaled (a stand-in's, fonts.py FontManager._stand_in,
// or under set_window_font_scale), and one not three texels a pixel across is from an atlas a bake
// fell to a lower oversampling for (FontManager._FIT): its stripes would miss their subpixels, so it
// is grey, the mean of the three texels. `scaled` is how far from one row a pixel counts (0.01: a half point at 50 px), the
// same as SCALED in overlay_renderer.py.
// A target is straight alpha, which holds no colour without cover: light an effect added over
// no cover (a glow on a view with no ground: colour, alpha 0) is resolved under the least cover
// that carries it, colour / `carry`, so whoever draws the target adds it back (colour times
// cover) and dims what is under it by that little. `carry` is the ceiling of a packed colour
// (Toggles.HDR.vertex_range), so nothing a vertex colour can paint is resolved otherwise; a
// target of bytes (no packed colours) holds no colour over 1, and the light is its own cover.
const VERTEX: &str = "#version 330 core
layout(location=0) in vec2 pos;layout(location=1) in vec2 uv;layout(location=2) in vec4 col;
uniform vec2 size;uniform int melty;uniform vec2 hdr;uniform mat3 wide;
out vec2 UV;out vec4 Color;
vec3 lin(vec3 c){return mix(c/12.92,pow((c+0.055)/1.055,vec3(2.4)),step(0.04045,c));}
vec4 decode(vec4 c){
  float abyte=c.a*255.0;bool sdr=abyte>=127.5;float alpha=(sdr?abyte-128.0:abyte)/127.0;vec3 rgb;
  if(sdr){rgb=lin(c.rgb);}else{vec3 code=c.rgb*255.0;
    vec3 v=hdr.x*exp2(hdr.y*((code-1.0)/254.0-1.0));v*=step(0.5,code);rgb=wide*v;}
  return vec4(rgb*alpha,alpha);}
void main(){UV=uv;Color=melty==1?decode(col):col;
  gl_Position=vec4(pos.x/size.x*2.-1.,1.-pos.y/size.y*2.,0.,1.);}";
const FRAGMENT: &str = "#version 330 core
in vec2 UV;in vec4 Color;uniform sampler2D image;uniform int resolve;uniform int melty;
uniform int atlas;uniform float gamma;uniform float tap;const float scaled=0.01;const float carry=64.;
layout(location=0,index=0) out vec4 Out;layout(location=0,index=1) out vec4 Cov;
void main(){vec4 c;vec3 cov=vec3(1.);float mean=1.;
  if(melty==1){c=vec4(Color.rgb/max(Color.a,1e-6),Color.a);
    if(resolve!=2){vec4 t=texture(image,UV);c.rgb*=t.rgb;cov=vec3(t.a);mean=t.a;
      if(atlas==1){vec2 fw=fwidth(UV);if(fw.x>0.0&&fw.y>0.0){vec2 px=1./vec2(textureSize(image,0));
        if(abs(fw.y/px.y-1.)>scaled||abs(fw.x/px.x-3.)>3.*scaled)cov=vec3((texture(image,UV-vec2(px.x,0.)).a+t.a+texture(image,UV+vec2(px.x,0.)).a)/3.);
        else if(tap!=0.)cov=vec3(texture(image,UV-vec2(tap,0.)).a,t.a,texture(image,UV+vec2(tap,0.)).a);
        cov=pow(cov,vec3(1.0/gamma));mean=(cov.r+cov.g+cov.b)/3.;}}}}
  else{c=resolve==2?Color:texture(image,UV)*Color;}
  Cov=vec4(cov*c.a,c.a*mean);c.a*=mean;
  if(resolve==1){c.a=max(c.a,min(max(c.r,max(c.g,c.b))/(melty==1?carry:1.),1.));if(c.a>0.)c.rgb/=c.a;}Out=c;}";

unsafe fn shader(kind: u32, src: &str) -> PyResult<u32> {
    let c = CString::new(src).map_err(|_| PyRuntimeError::new_err("NUL in shader source"))?;
    let s = glCreateShader(kind);
    glShaderSource(s, 1, &c.as_ptr(), ptr::null());
    glCompileShader(s);
    let mut ok = 0;
    glGetShaderiv(s, 0x8B81, &mut ok);
    if ok == 0 {
        let mut b = vec![0i8; 4096];
        glGetShaderInfoLog(s, 4096, ptr::null_mut(), b.as_mut_ptr());
        glDeleteShader(s);
        return Err(PyRuntimeError::new_err(
            std::ffi::CStr::from_ptr(b.as_ptr())
                .to_string_lossy()
                .to_string(),
        ));
    }
    Ok(s)
}

#[pymethods]
impl TextureCache {
    #[new]
    #[pyo3(signature=(budget=268435456))]
    fn new(budget: usize) -> PyResult<Self> {
        unsafe {
            let _guard = Guard::new();
            let vs=shader(0x8B31,VERTEX)?;
            let fs=shader(0x8B30,FRAGMENT)?;
            let p = glCreateProgram();
            glAttachShader(p, vs);
            glAttachShader(p, fs);
            glLinkProgram(p);
            glDeleteShader(vs);
            glDeleteShader(fs);
            let mut ok = 0;
            glGetProgramiv(p, 0x8B82, &mut ok);
            if ok == 0 {
                let mut b = vec![0i8; 4096];
                glGetProgramInfoLog(p, 4096, ptr::null_mut(), b.as_mut_ptr());
                glDeleteProgram(p);
                return Err(PyRuntimeError::new_err(
                    std::ffi::CStr::from_ptr(b.as_ptr())
                        .to_string_lossy()
                        .to_string(),
                ));
            }
            let mut s = Self {
                program: p,
                vao: 0,
                vbo: 0,
                ebo: 0,
                size_loc: glGetUniformLocation(p, b"size\0".as_ptr().cast()),
                resolve_loc: glGetUniformLocation(p, b"resolve\0".as_ptr().cast()),
                targets: HashMap::default(),
                packets: HashMap::default(),
                children: HashMap::default(),
                references: HashMap::default(),
                backgrounds: HashMap::default(),
                shared: false,
                workloads: HashMap::default(),
                replay_epoch: 0,
                policy_pending: HashSet::default(),
                policy_queue: VecDeque::new(),
                scratch: Vec::new(),
                scratch_allocations: 0,
                renders: 0,
                sampler: Sampler::default(),
                uploads: 0,
                budget,
                format: 0x8058,
                packed: false,
                hdr: (1., 1.),
                wide: [1., 0., 0., 0., 1., 0., 0., 0., 1.],
                gamma: 1.,
                atlas: 0,
                tap: 0.,
                packed_loc: glGetUniformLocation(p, b"melty\0".as_ptr().cast()),
                hdr_loc: glGetUniformLocation(p, b"hdr\0".as_ptr().cast()),
                wide_loc: glGetUniformLocation(p, b"wide\0".as_ptr().cast()),
                gamma_loc: glGetUniformLocation(p, b"gamma\0".as_ptr().cast()),
                atlas_loc: glGetUniformLocation(p, b"atlas\0".as_ptr().cast()),
                tap_loc: glGetUniformLocation(p, b"tap\0".as_ptr().cast()),
                looks: HashMap::default(),
                look_programs: HashMap::default(),
                look_vertex: 0,
                backdrop: None,
                underlays: HashMap::default(),
                unders: HashMap::default(),
                pointers: HashMap::default(),
                started: std::time::Instant::now(),
            };
            glGenVertexArrays(1, &mut s.vao);
            glGenBuffers(1, &mut s.vbo);
            glGenBuffers(1, &mut s.ebo);
            glBindVertexArray(s.vao);
            glBindBuffer(ARRAY, s.vbo);
            glBindBuffer(ELEMENT, s.ebo);
            for (i, n, t, norm, offset) in [
                (0, 2, 0x1406, 0, 0),
                (1, 2, 0x1406, 0, 8),
                (2, 4, 0x1401, 1, 16),
            ] {
                glEnableVertexAttribArray(i);
                glVertexAttribPointer(i, n, t, norm, 20, offset as *const c_void);
            }
            glUseProgram(p);
            glUniform1i(glGetUniformLocation(p, b"image\0".as_ptr().cast()), 0);
            Ok(s)
        }
    }
    /// Render Melty's packed vertex colours (hdr_color.py) in linear light
    /// into half-float targets. Call before the first capture: existing
    /// targets keep their format. `wide` is the column-major Rec. 2020 to sRGB matrix,
    /// `atlas` the font atlas texture whose glyph coverage takes `gamma`.
    fn melty_colors(&mut self, range: f32, octaves: f32, wide: [f32; 9], gamma: f32, atlas: u32) {
        self.packed = true;
        self.format = 0x881A;
        self.hdr = (range, octaves);
        self.wide = wide;
        self.gamma = gamma;
        self.atlas = atlas;
    }
    /// The frame's glyph treatment: the live font atlas texture, the coverage
    /// `gamma` and `tap`, one atlas texel in UV (negative for BGR stripes, 0
    /// for grayscale). True when it changed: rasters holding text are stale.
    fn glyphs(&mut self, atlas: u32, gamma: f32, tap: f32) -> bool {
        let changed = (self.atlas, self.gamma, self.tap) != (atlas, gamma, tap);
        (self.atlas, self.gamma, self.tap) = (atlas, gamma, tap);
        changed
    }
    /// Link once on the render thread. Only uniforms the linker kept need frame updates or a backdrop.
    fn effect_program(&mut self, number: u32, fragment: &str, uniforms: Vec<(String, usize)>) -> (bool, bool, bool) {
        if !self.look_programs.contains_key(&number) {
            let program = unsafe { self.look_program(fragment, &uniforms) };
            self.look_programs.insert(number, program);
        }
        self.look_programs[&number].as_ref().map_or((false, false, false), |p|
            (p.time >= 0, p.pointer >= 0, p.backdrop >= 0))
    }
    /// Sweep after composition, so a cached packet always keeps its programs, including failed links.
    fn trim_effects(&mut self) -> Vec<u32> {
        let live: HashSet<u32> = self.looks.values().flatten().map(|row| row.program).collect();
        let mut removed = Vec::new();
        self.look_programs.retain(|number, program| {
            if live.contains(number) { return true; }
            if let Some(p) = program { unsafe { glDeleteProgram(p.id); } }
            removed.push(*number);
            false
        });
        removed
    }
    /// The rows of a view again (the binding's DrawCapture.rows), when a value of an effect moved
    /// and no body ran: the pass that draws the view is to be replayed.
    fn effect_rows(&mut self, id: u64, rows: &[u8]) -> PyResult<()> {
        let size = std::mem::size_of::<LookRow>();
        if rows.len() % size != 0 {
            return Err(PyRuntimeError::new_err("effect rows are whole LookRow records"));
        }
        let held = self.looks.entry(id).or_default();
        for record in rows.chunks_exact(size) {
            // SAFETY: LookRow is plain 4 byte words, and the record is one of them.
            let row = unsafe { ptr::read_unaligned(record.as_ptr() as *const LookRow) };
            let at = row.index as usize;
            if at < held.len() { held[at] = row; }
        }
        Ok(())
    }
    /// The pointer in a view's own pixels, for its effects that read `mouse`. True when it moved.
    fn pointer(&mut self, id: u64, x: f32, y: f32) -> bool {
        self.pointers.insert(id, (x, y)) != Some((x, y))
    }
    fn target(&mut self, id: u64, w: i32, h: i32) -> PyResult<u32> {
        unsafe {
            if w <= 0 || h <= 0 || w > 8192 || h > 8192 {
                return Err(PyRuntimeError::new_err(
                    "cache boundary must be 1..8192 pixels",
                ));
            }
            if let Some(t) = self.targets.get(&id) {
                if t.w == w && t.h == h && t.fbo != 0 {
                    return Ok(t.tex);
                }
            }
            self.sampler.cancel_probes();
            // No hidden eviction that could leave retained packets sampling stale IDs.
            // This bounded experiment fails explicitly when its budget is exceeded.
            let used: usize = self
                .targets
                .iter()
                .filter(|(k, _)| **k != id)
                .map(|(_, t)| if t.fbo == 0 {0} else {(t.w * t.h * 4) as usize})
                .sum();
            let next_bytes = (w * h * 4) as usize;
            let largest = self.targets.iter().filter(|(k, _)| **k != id)
                .map(|(_, t)| if t.fbo == 0 {0} else {(t.w * t.h * 4) as usize})
                .max().unwrap_or(0).max(next_bytes);
            // Reserve enough space to replay any target, even after later allocations.
            if used + next_bytes + largest > self.budget {
                return Err(PyRuntimeError::new_err("prototype texture budget exceeded"));
            }
            let _guard = Guard::new();
            while used + next_bytes + self.scratch_bytes() > self.budget {
                self.scratch.remove(0).delete();
            }
            if let Some(t) = self.targets.get_mut(&id) {
                // Keep the texture name stable: parent command packets reference it.
                glBindTexture(TEX, t.tex);
                glTexImage2D(TEX, 0, self.format as i32, w, h, 0, 0x1908, 0x1401, ptr::null());
                for parameter in [0x2801,0x2800] { glTexParameteri(TEX,parameter,0x2601); }
                for parameter in [0x2802,0x2803] { glTexParameteri(TEX,parameter,0x812F); }
                if t.fbo == 0 {
                    glGenFramebuffers(1, &mut t.fbo);
                    glBindFramebuffer(FB, t.fbo);
                    glFramebufferTexture2D(FB, 0x8CE0, TEX, t.tex, 0);
                    if glCheckFramebufferStatus(FB) != 0x8CD5 {
                        glDeleteFramebuffers(1, &t.fbo); t.fbo = 0;
                        return Err(PyRuntimeError::new_err("prototype capture framebuffer incomplete"));
                    }
                }
                t.w = w;
                t.h = h;
                return Ok(t.tex);
            }
            let t = Target::new(w, h, self.format)?;
            let tex = t.tex;
            self.references.insert(tex, id);
            self.targets.insert(id, t);
            Ok(tex)
        }
    }
    // A stable logical reference reserves only a GL name, not pixel storage.
    // The same name survives promotion, demotion, parent packets and input focus.
    fn reference(&mut self, id: u64, w: i32, h: i32) -> PyResult<u32> {
        if w <= 0 || h <= 0 || w > 8192 || h > 8192 {
            return Err(PyRuntimeError::new_err("cache boundary must be 1..8192 pixels"));
        }
        self.shared = true;
        if let Some(t) = self.targets.get(&id) {
            if t.fbo != 0 { return self.target(id, w, h); }
        }
        let t = self.targets.entry(id).or_insert_with(|| {
            let mut tex = 0;
            unsafe { glGenTextures(1, &mut tex); }
            self.references.insert(tex, id);
            Target {tex, fbo: 0, w, h}
        });
        t.w = w; t.h = h;
        Ok(t.tex)
    }
    fn raster(&mut self, id: u64, enabled: bool) -> PyResult<bool> {
        let t = self.targets.get(&id).ok_or_else(|| PyRuntimeError::new_err("missing view reference"))?;
        if (t.fbo != 0) == enabled { return Ok(false); }
        if enabled {
            let (w,h) = (t.w,t.h);
            self.target(id,w,h)?;
        } else {
            let t = self.targets.get_mut(&id).unwrap();
            unsafe {
                let _guard = Guard::new();
                glDeleteFramebuffers(1, &t.fbo); t.fbo = 0;
                glBindTexture(TEX,t.tex);
                glTexImage2D(TEX,0,0x8058,0,0,0,0x1908,0x1401,ptr::null());
            }
        }
        Ok(true)
    }
    pub(crate) fn is_raster(&self, id: u64) -> bool { self.targets.get(&id).is_some_and(|t| t.fbo != 0) }
    fn shared_pass(&mut self, enabled: bool) {self.shared=enabled;}
    fn take_workloads(&mut self, limit: usize) -> Vec<(u64,u64,u64,u64,usize,usize)> {
        let mut result=vec![];
        for _ in 0..limit.min(256) {
            let Some(id)=self.policy_queue.pop_front() else {break;};
            self.policy_pending.remove(&id);
            if let Some(work)=self.workloads.get(&id) {
                result.push((id,work.refreshes,work.presentations,
                    work.presentations-work.last_refresh_presentation,work.payload_bytes,work.commands));
            }
        }
        result
    }
    fn capture_bytes(&self,id:u64)->usize {
        self.targets.get(&id).map_or(0,|t| if t.fbo==0 {0} else {(t.w*t.h*4) as usize})
        + self.workloads.get(&id).map_or(0,|entry|entry.payload_bytes)
    }
    fn representation_stats(&self) -> (usize,usize) {
        (self.targets.len(),self.targets.values().filter(|t|t.fbo!=0).count())
    }
    fn begin_packet(&mut self, id: u64) {
        let entry=self.workloads.entry(id).or_default();
        entry.payload_bytes=0; entry.commands=0;
        self.packets.insert(id, vec![]);
    }
    pub(crate) fn children(&mut self, id:u64, children:Vec<(u64,f32,f32,f32,f32)>) { self.children.insert(id,children); }
    /// The view is composed as one that does not scroll: the children it had as one that did are not its to replay.
    pub(crate) fn unscrolled(&mut self, id:u64) { if !self.children.is_empty() { self.children.remove(&id); } }
    /// Replace one view's packets from ImGui draw lists that are still alive in
    /// the capture, copying each buffer once without intermediate Python bytes
    /// or command wrappers. `shared` keeps a logical reference (promoted to a
    /// raster when `raster` is set); otherwise the view owns a raster target.
    /// Returns the capture's resident bytes and the texture-ID objects its
    /// commands reference, which the caller keeps alive with the packets.
    #[allow(clippy::too_many_arguments)]
    pub(crate) fn capture(&mut self, py: Python<'_>, id: u64, w: i32, h: i32, shared: bool, raster: bool,
                          lists: Vec<DrawBuffers>) -> PyResult<(usize, Py<pyo3::types::PyTuple>)> {
        if shared {
            self.reference(id, w, h)?;
            if raster { self.raster(id, true)?; }
        } else {
            self.target(id, w, h)?;
        }
        // Reuse the previous packets' buffers: a redraw usually has the same shape.
        let mut packets = self.packets.remove(&id).unwrap_or_default();
        let mut used = 0_usize;
        let (mut payload, mut total_commands) = (0_usize, 0_usize);
        let mut textures: Vec<Py<PyAny>> = Vec::new();
        let mut rows: Vec<LookRow> = Vec::new();
        for (cmd_ptr, cmd_count, vtx_ptr, vtx_count, idx_ptr, idx_count) in lists {
            if used == packets.len() {
                packets.push(Packet { vertices: vec![], indices: vec![], commands: vec![], spans: vec![], looks: vec![] });
            }
            let packet = &mut packets[used];
            used += 1;
            let commands = &mut packet.commands;
            commands.clear();
            packet.spans.clear();
            let mut offset = 0_usize;
            for index in 0..cmd_count {
                // SAFETY: the caller passes buffers of a draw list owned by its
                // live capture; nothing has drawn into it since capture end.
                let command = unsafe { &*(cmd_ptr as *const DrawCmd).add(index) };
                if command.idx_offset as usize != offset {
                    return Err(PyRuntimeError::new_err("unexpected ImGui draw command layout"));
                }
                let texture = if command.texture as usize & 1 == 1 {
                    // A level under effects: the texture is the address of its row, which is copied here.
                    // SAFETY: the row is the binding's, alive as long as the draw list it is named in.
                    let row = unsafe { ptr::read_unaligned((command.texture as usize & !1) as *const LookRow) };
                    let at = row.index as usize;
                    if rows.len() <= at { rows.resize(at + 1, LookRow::default()); }
                    rows[at] = row;
                    EFFECT | row.index
                } else if command.texture.is_null() { 0 } else {
                    let object = unsafe { Bound::from_borrowed_ptr(py, command.texture) };
                    let name = match object.extract::<u32>() {
                        Ok(name) => name,
                        Err(_) => object.call_method0(pyo3::intern!(py, "__int__"))?.extract::<u32>()?,
                    };
                    textures.push(object.unbind());
                    name
                };
                commands.push((texture, command.elem_count as i32,
                               (command.clip[0], command.clip[1], command.clip[2], command.clip[3]),
                               offset, command.vtx_offset as i32));
                offset += command.elem_count as usize;
            }
            if offset != idx_count {
                return Err(PyRuntimeError::new_err("unexpected ImGui draw command layout"));
            }
            let copy = |target: &mut Vec<u8>, pointer: usize, bytes: usize| {
                target.clear();
                if bytes != 0 && pointer != 0 {
                    target.extend_from_slice(unsafe { std::slice::from_raw_parts(pointer as *const u8, bytes) });
                }
            };
            copy(&mut packet.vertices, vtx_ptr, vtx_count * 20);
            copy(&mut packet.indices, idx_ptr, idx_count * 4);
            payload += packet.vertices.len() + packet.indices.len();
            total_commands += packet.commands.len();
        }
        packets.truncate(used);
        self.uploads += used as u64;
        self.packets.insert(id, packets);
        if !rows.is_empty() { self.looks.insert(id, rows); } else if !self.looks.is_empty() { self.looks.remove(&id); }
        let entry = self.workloads.entry(id).or_default();
        entry.payload_bytes = payload;
        entry.commands = total_commands;
        Ok((self.capture_bytes(id), pyo3::types::PyTuple::new(py, textures)?.unbind()))
    }
    pub(crate) fn place_child(
        &mut self,
        parent: u64,
        child: u64,
        rect: (f32, f32, f32, f32),
        clip: (f32, f32, f32, f32),
    ) -> PyResult<()> {
        let target = self
            .targets
            .get(&child)
            .ok_or_else(|| PyRuntimeError::new_err("missing child texture"))?;
        let tex = target.tex;
        // Cached pixels are never stretched to a fractional layout allocation.
        // Crop at snapped layout edges; keep one source texel per output pixel.
        let size = (target.w as f32, target.h as f32);
        let origin = ((rect.0 + 0.5).floor(), (rect.1 + 0.5).floor());
        let clip = ((clip.0 + 0.5).floor(), (clip.1 + 0.5).floor(),
                    (clip.2 + 0.5).floor(), (clip.3 + 0.5).floor());
        // Framework-generated child images are isolated texture commands. Keep
        // their place in the draw list while changing geometry without Python
        // execution of the parent. Other packet commands remain byte-identical.
        if let Some(packets) = self.packets.get_mut(&parent) {
            for packet in packets {
                for command in &mut packet.commands {
                    if command.0 != tex {
                        continue;
                    }
                    let (_, count, _, offset, base) = *command;
                    if count != 6 {
                        return Err(PyRuntimeError::new_err(
                            "layout child requires one framework image quad",
                        ));
                    }
                    let mut indices = std::collections::BTreeSet::new();
                    for i in offset..offset + 6 {
                        let at = u32::from_ne_bytes(
                            packet.indices[i * 4..i * 4 + 4].try_into().unwrap(),
                        ) as usize
                            + base as usize;
                        if at * 20 + 20 > packet.vertices.len() {
                            return Err(PyRuntimeError::new_err("invalid child image vertex"));
                        }
                        indices.insert(at);
                    }
                    for at in indices {
                        let p = at * 20;
                        let u =
                            f32::from_ne_bytes(packet.vertices[p + 8..p + 12].try_into().unwrap());
                        let v =
                            f32::from_ne_bytes(packet.vertices[p + 12..p + 16].try_into().unwrap());
                        packet.vertices[p..p + 4]
                            .copy_from_slice(&(origin.0 + u * size.0).to_ne_bytes());
                        packet.vertices[p + 4..p + 8]
                            .copy_from_slice(&(origin.1 + (1. - v) * size.1).to_ne_bytes());
                    }
                    command.2 = clip;
                }
            }
        }
        Ok(())
    }
    fn add_packet(
        &mut self,
        id: u64,
        vertices: &Bound<'_, PyAny>,
        indices: &Bound<'_, PyAny>,
        commands: Vec<Command>,
    ) -> PyResult<()> {
        // ImGui capture supplies bytes. Generic Vec<u8> argument extraction in
        // PyO3 iterates every byte; borrow the typed bytes and copy in bulk.
        // Keep owned packet buffers and the existing sequence input contract.
        let copy = |value: &Bound<'_, PyAny>| -> PyResult<Vec<u8>> {
            match value.downcast::<PyBytes>() {
                Ok(bytes) => Ok(bytes.as_bytes().to_vec()),
                Err(_) => value.extract(),
            }
        };
        self.store_packet(id, copy(vertices)?, copy(indices)?, commands)
    }
    #[pyo3(signature=(id, background=(0.0, 0.0, 0.0, 0.0)))]
    fn render(&mut self, id: u64, background: (f32, f32, f32, f32)) -> PyResult<()> {
        let _guard = unsafe { Guard::new() };
        self.backgrounds.insert(id,background);
        self.replay_epoch+=1;
        let entry=self.workloads.entry(id).or_default(); entry.refreshes+=1; entry.last_refresh_presentation=entry.presentations;
        self.render_inner(id, background)
    }
    pub(crate) fn render_many(&mut self, views: Vec<(u64, (f32, f32, f32, f32))>) -> PyResult<()> {
        let _guard = unsafe { Guard::new() };
        self.replay_epoch+=1;
        for (id, background) in &views {
            if !self.targets.contains_key(id) {return Err(PyRuntimeError::new_err("missing target"));}
            self.backgrounds.insert(*id,*background);
            // Visual staleness includes descendants, scrolling and placement,
            // regardless of whether the Python body needed recapture.
            let entry=self.workloads.entry(*id).or_default(); entry.refreshes+=1; entry.last_refresh_presentation=entry.presentations;
        }
        let views: Vec<_> = views.into_iter().filter(|(id,_)|self.targets.get(id).is_some_and(|t|t.fbo!=0)).collect();
        if self.sampler.armed && !views.is_empty() {
            let selected = self.sampler.selected(views.len());
            self.sampler.armed = false;
            for (index, (id, background)) in views.into_iter().enumerate() {
                self.sampler.armed = index == selected;
                self.render_inner(id, background)?;
            }
        } else {
            for (id, background) in views {
                self.render_inner(id, background)?;
            }
        }
        Ok(())
    }
    fn texture(&self, id: u64) -> Option<u32> {
        self.targets.get(&id).map(|t| t.tex)
    }
    pub(crate) fn image(&self, id: u64) -> Option<(u32, i32, i32)> {
        self.targets.get(&id).map(|t| (t.tex, t.w, t.h))
    }
    /// Experiment (glass-replay). The layers under the floating window `id`, bottom first: each a
    /// view with a texture, where it is in the window's own pixels and the part of it that shows
    /// there (left, top, right, bottom). `behind` then reads them under what the window drew, out
    /// to `margin` pixels past its edge. No layers: the window holds only its own pixels again.
    #[pyo3(signature=(id, margin=0, layers=None))]
    fn underlay(&mut self, id: u64, margin: i32, layers: Option<Vec<(u64, f32, f32, (f32, f32, f32, f32))>>) {
        match layers {
            Some(layers) => { self.underlays.insert(id, (margin.clamp(0, 512), layers)); }
            None => {
                self.underlays.remove(&id);
                if let Some(t) = self.unders.remove(&id) { unsafe { t.delete(); } }
            }
        }
    }
    fn remove(&mut self, id: u64) {
        self.underlays.remove(&id);
        if let Some(t) = self.unders.remove(&id) { unsafe { t.delete(); } }
        self.looks.remove(&id);
        self.pointers.remove(&id);
        self.packets.remove(&id);
        self.children.remove(&id);
        self.backgrounds.remove(&id);
        self.workloads.remove(&id); self.policy_pending.remove(&id);
        if let Some(t) = self.targets.remove(&id) {
            self.references.remove(&t.tex);
            unsafe {
                t.delete();
            }
        }
    }
    fn stats(&self) -> (u64, u64, usize, usize) {
        (
            self.renders,
            self.uploads,
            self.targets
                .values()
                .map(|t| if t.fbo == 0 {0} else {(t.w * t.h * 4) as usize})
                .sum(),
            self.packets
                .values()
                .flatten()
                .map(|p| p.vertices.len() + p.indices.len())
                .sum(),
        )
    }
    fn scratch_stats(&self) -> (usize, usize, u64) {
        (self.scratch.len(), self.scratch_bytes(), self.scratch_allocations)
    }
    fn calibration_environment(&self) -> Vec<String> { unsafe { Sampler::environment() } }
    fn calibration_arm(&mut self) { self.sampler.armed = true; }
    fn calibration_poll(&mut self) -> Vec<calibration::Observation> { unsafe { self.sampler.poll() } }
    fn calibration_pending(&self) -> usize { self.sampler.pending() }
    #[pyo3(signature=(context_lost=false))]
    fn calibration_cancel(&mut self, context_lost: bool) {
        if context_lost { self.sampler.context_lost(); }
        else { unsafe { self.sampler.close(); } }
    }
    fn calibration_probe(&mut self, operation: &str, size: i32) -> PyResult<bool> {
        unsafe { self.probe(operation, size) }
    }
    fn close(&mut self) {
        unsafe {
            self.sampler.close();
            for (_, t) in self.targets.drain() {
                t.delete();
            }
            self.packets.clear();
            self.children.clear();
            self.backgrounds.clear();
            self.references.clear();
            self.workloads.clear(); self.policy_pending.clear(); self.policy_queue.clear();
            for t in self.scratch.drain(..) {
                t.delete();
            }
            if let Some(t) = self.backdrop.take() { t.delete(); }
            for (_, t) in self.unders.drain() { t.delete(); }
            self.underlays.clear();
            for (_, program) in self.look_programs.drain() {
                if let Some(program) = program { glDeleteProgram(program.id); }
            }
            if self.look_vertex != 0 { glDeleteShader(self.look_vertex); self.look_vertex = 0; }
            self.looks.clear();
            self.pointers.clear();
            if self.program != 0 {
                glDeleteProgram(self.program);
                glDeleteBuffers(1, &self.vbo);
                glDeleteBuffers(1, &self.ebo);
                glDeleteVertexArrays(1, &self.vao);
                self.program = 0;
            }
        }
    }
}

impl TextureCache {
    fn store_packet(&mut self, id: u64, vertices: Vec<u8>, indices: Vec<u8>, commands: Vec<Command>) -> PyResult<()> {
        if vertices.len() % 20 != 0 || indices.len() % 4 != 0 {
            return Err(PyRuntimeError::new_err(
                "expected ImGui 20-byte vertices / 32-bit indices",
            ));
        }
        for (_, count, _, offset, base) in &commands {
            if *count < 0
                || *base < 0
                || offset.saturating_add(*count as usize).saturating_mul(4) > indices.len()
            {
                return Err(PyRuntimeError::new_err("invalid draw-command range"));
            }
        }
        let entry=self.workloads.entry(id).or_default();
        entry.payload_bytes+=vertices.len()+indices.len(); entry.commands+=commands.len();
        self.packets.entry(id).or_default().push(Packet {
            vertices,
            indices,
            commands,
            spans: vec![],
            looks: vec![],
        });
        self.uploads += 1;
        Ok(())
    }
    fn scratch_bytes(&self) -> usize {
        self.scratch.iter().map(|t| if t.fbo == 0 {0} else {(t.w * t.h * 4) as usize}).sum()
    }
    /// The first backdrop read in a pass needs a copy the size of that pass.
    unsafe fn ready_looks(&mut self, wanted: &[(u64, u32)], w: i32, h: i32) -> PyResult<bool> {
        let behind = wanted.iter().any(|(node, index)| {
            self.looks.get(node).and_then(|rows| rows.get(*index as usize))
                .and_then(|row| self.look_programs.get(&row.program))
                .is_some_and(|entry| entry.as_ref().is_some_and(|p| p.backdrop >= 0))
        });
        if behind && !self.backdrop.as_ref().is_some_and(|t| t.w == w && t.h == h) {
            if let Some(old) = self.backdrop.take() { old.delete(); }
            self.backdrop = Some(Target::new(w, h, self.format)?);
        }
        Ok(behind)
    }
    unsafe fn look_program(&mut self, source: &str, uniforms: &[(String, usize)]) -> Option<LookProgram> {
        if self.look_vertex == 0 {
            self.look_vertex = shader(0x8B31, VERTEX_LOOK).ok()?;
        }
        let fragment = match shader(0x8B30, source) {
            Ok(fragment) => fragment,
            Err(error) => {
                Python::with_gil(|py| say(&format!(
                    "meltygui: an effect does not compile, so its fills are drawn as written:\n{}\n", error.value(py))));
                return None;
            }
        };
        let p = glCreateProgram();
        glAttachShader(p, self.look_vertex);
        glAttachShader(p, fragment);
        glLinkProgram(p);
        glDeleteShader(fragment);
        let mut ok = 0;
        glGetProgramiv(p, 0x8B82, &mut ok);
        if ok == 0 {
            let mut b = vec![0i8; 4096];
            glGetProgramInfoLog(p, 4096, ptr::null_mut(), b.as_mut_ptr());
            glDeleteProgram(p);
            say(&format!("meltygui: an effect does not link, so its fills are drawn as written:\n{}\n",
                         std::ffi::CStr::from_ptr(b.as_ptr()).to_string_lossy()));
            return None;
        }
        let at = |name: &str| CString::new(name).map_or(-1, |n| glGetUniformLocation(p, n.as_ptr()));
        Some(LookProgram {
            id: p, size: at("size"), melty: at("melty"), hdr: at("hdr"), wide: at("wide"),
            rect: at("rect"), corners: at("corners"), pass: at("whole"), pointer: at("pointer"), time: at("time"),
            values: uniforms.iter().map(|(name, count)| (at(name), *count)).collect(),
            backdrop: at("backdrop"),
            underlay: at("underlay"), underlay_map: at("underlayMap"), underlaid: at("underlaid"),
        })
    }
    /// Draw one effect command of the pass `w` by `h` that is being accumulated (and is bound): the
    /// row `row` of `node`, whose view is at `origin` in the pass, under the scissor `clip` (x, y
    /// from the bottom, width, height). False when its program is not there (it does not compile):
    /// the caller draws the fill as written, and nothing for a part that goes under a shape.
    /// The effect program and its blend stay current for the commands that follow (`pass`): a run
    /// of one program is given the pass once and each command its own row. `leave_looks` ends it.
    #[allow(clippy::too_many_arguments)]
    unsafe fn draw_look(&self, pass: &mut LookPass, node: u64, row: &LookRow, origin: (f32, f32), w: i32, h: i32,
                        clip: (i32, i32, i32, i32), count: i32, offset: usize, base: i32) -> bool {
        let Some(Some(program)) = self.look_programs.get(&row.program) else { return false; };
        if program.backdrop >= 0 {
            // What is behind the shape is the pass as drawn so far: copied, since a pass cannot read
            // itself, and only where it was drawn since the last copy. The copy is a texture on the
            // second unit from here to the end of the pass (which draws with the first), and is
            // written from the pass as it is bound: no framebuffer is bound for it, which is what a
            // copy costs (measured: a blit to a framebuffer of its own took as long for a few
            // pixels as for the whole pass).
            let Some(backdrop) = &self.backdrop else { return false; };
            let (left, bottom, right, top) = pass.dirty;
            if pass.unit.is_none() || (right > left && top > bottom) {
                glActiveTexture(0x84C1);
                if pass.unit.is_none() {
                    pass.unit = Some((integer(0x8069), integer(0x8919)));
                    glBindSampler(1, 0);
                    glBindTexture(TEX, backdrop.tex);
                }
                if right > left && top > bottom {
                    glCopyTexSubImage2D(TEX, 0, left, bottom, left, bottom, right - left, top - bottom);
                    pass.dirty = (0, 0, 0, 0);
                }
                glActiveTexture(0x84C0);
            }
        }
        if pass.program != Some(row.program) {
            glUseProgram(program.id);
            if program.backdrop >= 0 { glUniform1i(program.backdrop, 1); }
            if program.underlaid >= 0 {
                glUniform1i(program.underlaid, pass.under.is_some() as i32);
                if let Some((x, y, uw, uh)) = pass.under {
                    glUniform1i(program.underlay, 2);
                    glUniform4f(program.underlay_map, x, y, uw, uh);
                }
            }
            glUniform2f(program.size, w as f32, h as f32);
            glUniform1i(program.melty, self.packed as i32);
            glUniform2f(program.hdr, self.hdr.0, self.hdr.1);
            glUniformMatrix3fv(program.wide, 1, 0, self.wide.as_ptr());
            glUniform2f(program.pass, w as f32, h as f32);
            glUniform1f(program.time, self.started.elapsed().as_secs_f32());
            if pass.program.is_none() {
                // What a body returns is premultiplied, and may be more light than its alpha covers.
                glBlendFuncSeparate(1, 0x0303, 1, 0x0303);
            }
            pass.program = Some(row.program);
        }
        let (x, y) = origin;
        glUniform4f(program.rect, row.rect[0] + x, row.rect[1] + y, row.rect[2] + x, row.rect[3] + y);
        glUniform4f(program.corners, row.radii[0], row.radii[1], row.radii[2], row.radii[3]);
        if program.pointer >= 0 {
            let pointer = self.pointers.get(&node).copied().unwrap_or((-1e6, -1e6));
            glUniform2f(program.pointer, pointer.0 + x, pointer.1 + y);
        }
        let mut at = 0;
        for (place, floats) in &program.values {
            let v = &row.values[at.min(LOOK_VALUES - 4)..];
            match floats {
                1 => glUniform1f(*place, v[0]),
                2 => glUniform2f(*place, v[0], v[1]),
                3 => glUniform3f(*place, v[0], v[1], v[2]),
                _ => glUniform4f(*place, v[0], v[1], v[2], v[3]),
            }
            at += floats;
        }
        glDrawElementsBaseVertex(4, count, 0x1405, (offset * 4) as *const c_void, base);
        if pass.behind { pass.drew(clip.0, clip.1, clip.2, clip.3); }
        true
    }
    /// Experiment (glass-replay). Compose the layers under the window `id` (`underlay`) into a
    /// texture of its own: the window's rectangle and its margin around it, premultiplied, drawn
    /// by the pass's own program as `replay` set it up. The pass (`fbo`, `w` by `h`) is bound again
    /// and the texture is left on the third unit for `behind`. Returns what `draw_look` hands a
    /// program (the margin, the texture's size) and the host's texture and sampler of that unit.
    #[allow(clippy::type_complexity)]
    unsafe fn compose_under(&mut self, id: u64, w: i32, h: i32, fbo: u32) -> PyResult<Option<((f32, f32, f32, f32), (i32, i32))>> {
        let (margin, layers) = match self.underlays.get(&id) {
            Some((margin, layers)) => (*margin, layers.clone()),
            None => return Ok(None),
        };
        let (uw, uh) = (w + 2 * margin, h + 2 * margin);
        if !self.unders.get(&id).is_some_and(|t| t.w == uw && t.h == uh) {
            if let Some(old) = self.unders.remove(&id) { old.delete(); }
            let made = Target::new(uw, uh, self.format)?;
            self.unders.insert(id, made);
        }
        let (texture, target) = match self.unders.get(&id) {
            Some(t) => (t.tex, t.fbo),
            None => return Ok(None),
        };
        glBindFramebuffer(FB, target);
        glViewport(0, 0, uw, uh);
        glUniform2f(self.size_loc, uw as f32, uh as f32);
        glDisable(0x0C11);
        glClearColor(0., 0., 0., 0.);
        glClear(0x4000);
        glEnable(0x0C11);
        glUniform1i(self.resolve_loc, 0);
        glUniform1i(self.atlas_loc, 0);
        let indices: [u32; 6] = [0, 1, 2, 0, 2, 3];
        glBufferData(ELEMENT, 24, indices.as_ptr().cast(), 0x88E0);
        let m = margin as f32;
        for (layer, x, y, clip) in &layers {
            let Some(image) = self.targets.get(layer) else { continue; };
            if image.fbo == 0 { continue; }
            let (left, top) = ((*x + 0.5).floor() + m, (*y + 0.5).floor() + m);
            let (clip_left, clip_top) = ((clip.0 + m).floor().max(0.), (clip.1 + m).floor().max(0.));
            let (right, bottom) = ((clip.2 + m).ceil().min(uw as f32), (clip.3 + m).ceil().min(uh as f32));
            if right <= clip_left || bottom <= clip_top { continue; }
            let (iw, ih) = (image.w as f32, image.h as f32);
            let mut vertices = [0_u8; 80];
            for (i, (px, py, u, v)) in [(left, top, 0_f32, 1_f32), (left + iw, top, 1., 1.),
                (left + iw, top + ih, 1., 0.), (left, top + ih, 0., 0.)].into_iter().enumerate() {
                for (j, f) in [px, py, u, v].into_iter().enumerate() {
                    vertices[i * 20 + j * 4..i * 20 + j * 4 + 4].copy_from_slice(&f.to_ne_bytes());
                }
                vertices[i * 20 + 16..i * 20 + 20].fill(255);
            }
            glBufferData(ARRAY, 80, vertices.as_ptr().cast(), 0x88E0);
            glScissor(clip_left as i32, uh - bottom as i32, (right - clip_left) as i32, (bottom - clip_top) as i32);
            glBindTexture(TEX, image.tex);
            glDrawElementsBaseVertex(4, 6, 0x1405, ptr::null(), 0);
        }
        glBindFramebuffer(FB, fbo);
        glViewport(0, 0, w, h);
        glUniform2f(self.size_loc, w as f32, h as f32);
        glActiveTexture(0x84C2);
        let host = (integer(0x8069), integer(0x8919));
        glBindSampler(2, 0);
        glBindTexture(TEX, texture);
        glActiveTexture(0x84C0);
        Ok(Some(((m, m, uw as f32, uh as f32), host)))
    }
    /// Draw the `at`th command of `extra`: the reach of the ground of a view this pass draws as a
    /// texture (shared_replay.rs: `reaches`). Its indices and vertices were uploaded after
    /// `indices` and `vertices` of the pass's own.
    unsafe fn draw_under(&self, pass: &mut LookPass, extra: &Packet, at: usize, w: i32, h: i32, indices: usize, vertices: i32) {
        let (tex, count, (x1, y1, x2, y2), offset, base) = &extra.commands[at];
        let (x, y) = (x1.floor().max(0.) as i32, y1.floor().max(0.) as i32);
        let (right, bottom) = (x2.ceil().min(w as f32) as i32, y2.ceil().min(h as f32) as i32);
        if right <= x || bottom <= y { return; }
        let (node, row, ox, oy) = extra.looks[(*tex & !EFFECT) as usize];
        let Some(row) = self.looks.get(&node).and_then(|rows| rows.get(row as usize)) else { return; };
        glScissor(x, h - bottom, right - x, bottom - y);
        self.draw_look(pass, node, row, (ox, oy), w, h, (x, h - bottom, right - x, bottom - y), *count, offset + indices, base + vertices);
    }
    /// The pass's own program and blend are current again after a run of effect commands.
    unsafe fn leave_looks(&self, pass: &mut LookPass) {
        pass.program = None;
        glUseProgram(self.program);
        glBlendFuncSeparate(0x88F9, 0x88FA, 1, 0x0303);
    }
    /// A pass is drawn: the second unit is the host's again.
    unsafe fn end_looks(&self, pass: &mut LookPass) {
        if pass.program.is_some() { self.leave_looks(pass); }
        if let Some((texture, sampler)) = pass.unit.take() {
            glActiveTexture(0x84C1);
            glBindTexture(TEX, texture as u32);
            glBindSampler(1, sampler as u32);
            glActiveTexture(0x84C0);
        }
    }
    // The caller owns a Guard for either this replay or a whole composition batch.
    fn render_inner(&mut self, id: u64, background: (f32, f32, f32, f32)) -> PyResult<()> {
        let sample = if self.sampler.armed && !self.shared {
            self.sampler.armed = false;
            let pixels = self.targets.get(&id).map_or(0, |t| t.w as u64 * t.h as u64);
            unsafe { self.sampler.begin("replay", id, pixels) }
        } else { false };
        let result = self.replay(id, background);
        if sample { unsafe { self.sampler.end(result.is_ok()); } }
        result
    }
    fn replay(&mut self, id: u64, background: (f32, f32, f32, f32)) -> PyResult<()> {
        unsafe {
            let target = self
                .targets
                .get(&id)
                .ok_or_else(|| PyRuntimeError::new_err("missing target"))?;
            let (w, h, target_fbo) = (target.w, target.h, target.fbo);
            let index = if let Some(index) = self.scratch.iter().position(|s| s.w == w && s.h == h) {
                index
            } else {
                self.sampler.cancel_probes();
                let used: usize = self.targets.values().map(|t| if t.fbo == 0 {0} else {(t.w * t.h * 4) as usize}).sum();
                let bytes = (w * h * 4) as usize;
                if used + bytes > self.budget {
                    return Err(PyRuntimeError::new_err("prototype texture budget exceeded"));
                }
                while self.scratch.len() >= 8 || used + self.scratch_bytes() + bytes > self.budget {
                    self.scratch.remove(0).delete();
                }
                self.scratch.push(Target::new(w, h, self.format)?);
                self.scratch_allocations += 1;
                self.scratch.len() - 1
            };
            // LRU pool of transient accumulation targets, independent of view caches.
            let scratch = self.scratch.remove(index);
            let (scratch_fbo, scratch_tex) = (scratch.fbo, scratch.tex);
            self.scratch.push(scratch);
            glBindFramebuffer(FB, scratch_fbo);
            glViewport(0, 0, w, h);
            glColorMask(1, 1, 1, 1);
            for p in [0x0B71, 0x0B44, 0x0B90, 0x8DB9, 0x0C11] {
                glDisable(p);
            }
            let (mut r, mut g, mut b, a) = background;
            if self.packed {
                // A tint is an extended sRGB colour (over 1 is HDR, under 0 wide gamut); the target holds linear light.
                let linear = |c: f32| { let a = c.abs(); (if a <= 0.04045 { a / 12.92 } else { ((a + 0.055) / 1.055).powf(2.4) }).copysign(c) };
                (r, g, b) = (linear(r), linear(g), linear(b));
            }
            glClearColor(r * a, g * a, b * a, a);
            glClear(0x4000);
            glEnable(0x0BE2);
            glBlendEquationSeparate(0x8006, 0x8006);
            // Lever: SRC1_COLOR / ONE_MINUS_SRC1_COLOR, the per-channel coverage blend.
            glBlendFuncSeparate(0x88F9, 0x88FA, 1, 0x0303);
            glUseProgram(self.program);
            glUniform2f(self.size_loc, w as f32, h as f32);
            glUniform1i(self.resolve_loc, 0);
            glUniform1i(self.packed_loc, self.packed as i32);
            glUniform2f(self.hdr_loc, self.hdr.0, self.hdr.1);
            glUniformMatrix3fv(self.wide_loc, 1, 0, self.wide.as_ptr());
            glUniform1f(self.gamma_loc, self.gamma);
            glUniform1f(self.tap_loc, self.tap);
            glUniform1i(self.atlas_loc, 0);
            glBindVertexArray(self.vao);
            glBindBuffer(ARRAY, self.vbo);
            glBindBuffer(ELEMENT, self.ebo);
            glBindSampler(0, 0);
            glEnable(0x0C11);
            // Experiment (glass-replay): a floating window's `behind` reads the layers under it.
            let beneath = self.compose_under(id, w, h, scratch_fbo)?;
            let layered = beneath.map(|(map, _)| map);
            if self.shared {
                let packet = self.flatten(id, (0.,0.), (0.,0.,w as f32,h as f32), false)?;
                for (node,_,_) in &packet.spans {
                    let entry=self.workloads.entry(*node).or_default();
                    if entry.epoch==self.replay_epoch {continue;}
                    entry.epoch=self.replay_epoch; entry.presentations+=1;
                    if self.policy_pending.insert(*node) {self.policy_queue.push_back(*node);}
                }
                let candidates:Vec<_>=if self.sampler.armed {
                    packet.spans.iter().copied().filter(|(node,_,_)|*node==id || self.targets[node].fbo==0).collect()
                } else {vec![]};
                let sample=if self.sampler.armed && !candidates.is_empty() {
                    self.sampler.armed=false;
                    Some(candidates[self.sampler.selected(candidates.len())])
                } else {None};
                let mut sampling=false;
                let mut looks = LookPass::new(false, w, h);
                looks.under = layered;
                if !packet.looks.is_empty() {
                    let wanted: Vec<(u64, u32)> = packet.looks.iter().map(|(node, row, _, _)| (*node, *row)).collect();
                    looks.behind = self.ready_looks(&wanted, w, h)?;
                    glBindFramebuffer(FB, scratch_fbo);
                    glUseProgram(self.program);
                }
                glBufferData(ARRAY, packet.vertices.len() as isize, packet.vertices.as_ptr().cast(), 0x88E0);
                glBufferData(ELEMENT, packet.indices.len() as isize, packet.indices.as_ptr().cast(), 0x88E0);
                for (index,(tex,count,(x1,y1,x2,y2),offset,base)) in packet.commands.iter().enumerate() {
                    if let Some((node,start,_))=sample {
                        if index==start {
                            let t=&self.targets[&node];
                            sampling=self.sampler.begin("replay",node,(t.w*t.h) as u64);
                        }
                    }
                    let x=x1.floor().max(0.) as i32; let y=y1.floor().max(0.) as i32;
                    let right=x2.ceil().min(w as f32) as i32; let bottom=y2.ceil().min(h as f32) as i32;
                    if right>x && bottom>y && *count!=0 {
                    glScissor(x,h-bottom,right-x,bottom-y);
                    // An effect command: drawn by its row's program, or as the fill it is when that is broken.
                    let mut tex = tex;
                    if *tex >= EFFECT {
                        let (node, row, ox, oy) = packet.looks[(*tex & !EFFECT) as usize];
                        if let Some(row) = self.looks.get(&node).and_then(|rows| rows.get(row as usize)) {
                            if self.draw_look(&mut looks, node, row, (ox, oy), w, h, (x,h-bottom,right-x,bottom-y), *count, *offset, *base)
                                || row.flags & LOOK_UNDER != 0 {
                                if sampling && sample.is_some_and(|(_,_,end)|index+1==end) { self.sampler.end(true); sampling=false; }
                                continue;
                            }
                        }
                        tex = &0;
                    }
                    if looks.program.is_some() { self.leave_looks(&mut looks); }
                    glUniform1i(self.resolve_loc, if *tex==0 {2} else {0});
                    glUniform1i(self.atlas_loc, (self.atlas != 0 && *tex == self.atlas) as i32);
                    glBindTexture(TEX,*tex);
                    glDrawElementsBaseVertex(4,*count,0x1405,(offset*4) as *const c_void,*base);
                    if looks.behind { looks.drew(x,h-bottom,right-x,bottom-y); }
                    }
                    if sampling && sample.is_some_and(|(_,_,end)|index+1==end) {
                        self.sampler.end(true); sampling=false;
                    }
                }
                self.end_looks(&mut looks);
            } else {
            let mut looks = LookPass::new(false, w, h);
            looks.under = layered;
            // What goes under the ground of the views this one draws as textures, past their
            // rectangles: drawn by this pass, before each texture. A surface with no effect has none.
            let under = if self.looks.is_empty() { Vec::new() } else { self.reaches(id, (0., 0., w as f32, h as f32)) };
            let mut wanted: Vec<(u64, u32)> = self.looks.get(&id).map_or(vec![], |rows| (0..rows.len() as u32).map(|row| (id, row)).collect());
            for (extra, _) in under.iter().flatten() {
                wanted.extend(extra.looks.iter().map(|(node, row, _, _)| (*node, *row)));
            }
            if !wanted.is_empty() {
                looks.behind = self.ready_looks(&wanted, w, h)?;
                glBindFramebuffer(FB, scratch_fbo);
                glUseProgram(self.program);
            }
            for (number, packet) in self
                .packets
                .get(&id)
                .ok_or_else(|| PyRuntimeError::new_err("missing command packet"))?
                .iter()
                .enumerate()
            {
                let extra = under.get(number).and_then(Option::as_ref);
                if let Some((extra, _)) = extra {
                    // One buffer: the packet's own, then what goes under the views it draws.
                    let vertices = [packet.vertices.as_slice(), extra.vertices.as_slice()].concat();
                    let indices = [packet.indices.as_slice(), extra.indices.as_slice()].concat();
                    glBufferData(ARRAY, vertices.len() as isize, vertices.as_ptr().cast(), 0x88E0);
                    glBufferData(ELEMENT, indices.len() as isize, indices.as_ptr().cast(), 0x88E0);
                } else {
                glBufferData(
                    ARRAY,
                    packet.vertices.len() as isize,
                    packet.vertices.as_ptr().cast(),
                    0x88E0,
                );
                glBufferData(
                    ELEMENT,
                    packet.indices.len() as isize,
                    packet.indices.as_ptr().cast(),
                    0x88E0,
                );
                }
                let (own_indices, own_vertices, mut next) = (packet.indices.len() / 4, (packet.vertices.len() / 20) as i32, 0);
                for (at, (tex, count, (x1, y1, x2, y2), offset, base)) in packet.commands.iter().enumerate() {
                    if let Some((extra, before)) = extra {
                        while next < before.len() && before[next] == at {
                            self.draw_under(&mut looks, extra, next, w, h, own_indices, own_vertices);
                            next += 1;
                        }
                    }
                    let x = x1.floor().max(0.) as i32;
                    let y = y1.floor().max(0.) as i32;
                    let right = x2.ceil().min(w as f32) as i32;
                    let bottom = y2.ceil().min(h as f32) as i32;
                    if right <= x || bottom <= y || *count == 0 {
                        continue;
                    }
                    glScissor(x, h - bottom, right - x, bottom - y);
                    let clip = (x, h - bottom, right - x, bottom - y);
                    if *tex >= EFFECT {
                        // An effect command of this view: by its row's program, or as the fill it is when that is broken.
                        let row = self.looks.get(&id).and_then(|rows| rows.get((*tex & !EFFECT) as usize));
                        if !row.is_some_and(|row| self.draw_look(&mut looks, id, row, (0., 0.), w, h, clip, *count, *offset, *base)
                                                  || row.flags & LOOK_UNDER != 0) {
                            if looks.program.is_some() { self.leave_looks(&mut looks); }
                            glUniform1i(self.resolve_loc, 2);
                            glDrawElementsBaseVertex(4, *count, 0x1405, (offset * 4) as *const c_void, *base);
                            glUniform1i(self.resolve_loc, 0);
                            if looks.behind { looks.drew(clip.0, clip.1, clip.2, clip.3); }
                        }
                        continue;
                    }
                    if looks.program.is_some() { self.leave_looks(&mut looks); }
                    glUniform1i(self.atlas_loc, (self.atlas != 0 && *tex == self.atlas) as i32);
                    glBindTexture(TEX, *tex);
                    glDrawElementsBaseVertex(
                        4,
                        *count,
                        0x1405,
                        (offset * 4) as *const c_void,
                        *base,
                    );
                    if looks.behind { looks.drew(clip.0, clip.1, clip.2, clip.3); }
                }
            }
            if looks.program.is_some() { self.leave_looks(&mut looks); }
            // Viewport contents are selected by the local spatial index. Never
            // scan or rewrite the parent's captured packet for offscreen children.
            if let Some(children)=self.children.get(&id) {
                let extra = under.last().and_then(Option::as_ref);
                let indices:[u32;6]=[0,1,2,0,2,3];
                glBufferData(ELEMENT,24,indices.as_ptr().cast(),0x88E0);
                let mut next = 0;
                for (at,(child,x,y,cw,ch)) in children.iter().enumerate() {
                    if let Some((extra, before)) = extra {
                        if next < before.len() && before[next] == at {
                            // The reach of this child's ground, under its texture: its own buffers, then the quad's again.
                            glBufferData(ARRAY, extra.vertices.len() as isize, extra.vertices.as_ptr().cast(), 0x88E0);
                            glBufferData(ELEMENT, extra.indices.len() as isize, extra.indices.as_ptr().cast(), 0x88E0);
                            while next < before.len() && before[next] == at {
                                self.draw_under(&mut looks, extra, next, w, h, 0, 0);
                                next += 1;
                            }
                            if looks.program.is_some() { self.leave_looks(&mut looks); }
                            glBufferData(ELEMENT,24,indices.as_ptr().cast(),0x88E0);
                        }
                    }
                    let target=self.targets.get(child).ok_or_else(||PyRuntimeError::new_err("visible child has no texture"))?;
                    let left=(x+0.5).floor();let top=(y+0.5).floor();
                    let right=(x+cw+0.5).floor().min(w as f32);let bottom=(y+ch+0.5).floor().min(h as f32);
                    let clip_left=left.max(0.);let clip_top=top.max(0.);
                    if right<=clip_left || bottom<=clip_top {continue;}
                    let mut vertices=[0_u8;80];
                    for (i,(px,py,u,v)) in [(left,top,0_f32,1_f32),
                        (left+target.w as f32,top,1.,1.),
                        (left+target.w as f32,top+target.h as f32,1.,0.),
                        (left,top+target.h as f32,0.,0.)].into_iter().enumerate() {
                        for (j,f) in [px,py,u,v].into_iter().enumerate() {vertices[i*20+j*4..i*20+j*4+4].copy_from_slice(&f.to_ne_bytes());}
                        vertices[i*20+16..i*20+20].fill(255);
                    }
                    glBufferData(ARRAY,80,vertices.as_ptr().cast(),0x88E0);
                    glScissor(clip_left as i32,h-bottom as i32,(right-clip_left) as i32,(bottom-clip_top) as i32);
                    glBindTexture(TEX,target.tex);
                    glDrawElementsBaseVertex(4,6,0x1405,ptr::null(),0);
                }
            }
            self.end_looks(&mut looks);
            }
            if let Some((_, (texture, sampler))) = beneath {
                glActiveTexture(0x84C2);
                glBindTexture(TEX, texture as u32);
                glBindSampler(2, sampler as u32);
                glActiveTexture(0x84C0);
            }
            // Resolve premultiplied accumulation to straight-alpha ImGui textures.
            // This prevents double-multiplication at nested cache boundaries.
            glBindFramebuffer(FB, target_fbo);
            glDisable(0x0BE2);
            glDisable(0x0C11);
            glUniform1i(self.resolve_loc, 1);
            glUniform1i(self.atlas_loc, 0);
            glBindTexture(TEX, scratch_tex);
            let mut vertices = Vec::<u8>::new();
            for (x, y, u, v) in [
                (0., 0., 0., 1.),
                (w as f32, 0., 1., 1.),
                (w as f32, h as f32, 1., 0.),
                (0., h as f32, 0., 0.),
            ] {
                for f in [x, y, u, v] {
                    vertices.extend_from_slice(&f.to_ne_bytes());
                }
                vertices.extend_from_slice(&[255; 4]);
            }
            let indices: [u32; 6] = [0, 1, 2, 0, 2, 3];
            glBufferData(
                ARRAY,
                vertices.len() as isize,
                vertices.as_ptr().cast(),
                0x88E0,
            );
            glBufferData(ELEMENT, 24, indices.as_ptr().cast(), 0x88E0);
            glDrawElementsBaseVertex(4, 6, 0x1405, ptr::null(), 0);
            self.renders += 1;
            Ok(())
        }
    }
}
