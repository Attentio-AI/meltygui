"""Metal execution of TileCacheMasked's depth, shadow, window and glow passes.

Mark ordering and retention stay in TileCacheMasked; this module replaces its
framebuffer passes. Coordinates keep the desktop cache's top-anchored, Y-up contract.
"""
from __future__ import annotations
from math import ceil, floor, radians, tan
import struct

from meltygui.core.melty import Melty
from meltygui.core.runtime.toggles import Toggles


def integer_rect(bounds):
    x0, y0, x1, y1 = bounds
    x, y = floor(x0), floor(y0)
    return x, y, max(0, ceil(x1)-x), max(0, ceil(y1)-y)


def intersection(a, b):
    if a is None:
        return b
    if b is None:
        return a
    return max(a[0],b[0]), max(a[1],b[1]), min(a[2],b[2]), min(a[3],b[3])


class MetalTileBackend:
    def __init__(self, renderer):
        self.renderer = renderer
        self.mask_target = None
        self.targets = {}
        self.full_mask_generation = 0

    def target(self, name, w, h, format="r16"):
        handle = self.renderer.target((id(self), name), w, h, format)
        self.targets[name] = handle
        return handle

    def begin_masks(self, cache, w, h):
        if w <= 0 or h <= 0:
            return
        cache._full_mask_tex = cache._full_mask_fbo = self.target("full_mask", w, h)
        cache._fb_size = (w, h)

    def cleanup(self, cache):
        self.full_mask_generation += 1
        for name, handle in self.targets.items():
            self.renderer.delete_texture(handle)
            self.renderer._targets.pop((id(self),name),None)
        self.targets.clear()
        for name in ("full_mask", "glow", "win_mask"):
            setattr(cache, "_"+name+"_fbo", None)
            setattr(cache, "_"+name+"_tex", None)
        cache._win_rects_tex = None
        cache._win_mask_size = None
        cache._win_z_by_ds = {}
        cache._glow_size = None
        cache._glow_tex_empty = True
        cache._mask_sig_prev = None
        cache._fb_size = (0,0)
        self.mask_target = None

    def rounded(self, target, rect, rank, radius=0, margin=0, clip=None, blend="replace"):
        if rect[2]<=0 or rect[3]<=0:
            return
        if radius > 0:
            self.renderer.draw("mask_rounded",target,rect=rect,clip=clip,blend=blend,
                uRankNorm=rank,uRectSize=rect[2:],uCornerRadius=radius,uMargin=margin)
        else:
            self.renderer.draw("mask",target,rect=rect,clip=clip,blend=blend,uRankNorm=rank)

    def build_windows(self, cache, xform):
        dp_x,dp_y,sx,sy,fw,fh=xform
        tex=self.target("win_mask",fw,fh)
        cache._win_mask_tex=cache._win_mask_fbo=tex
        cache._win_mask_size=(fw,fh)
        cache._win_z_by_ds={}
        self.renderer.native.clear_texture(tex,(0,0,0,0))
        rows=[]
        z=0
        for ds in getattr(Melty,"paint_ordered_ds",None) or ():
            if (ds is None or ds.abs_closed or ds.closed or getattr(ds,"_hidden_offscreen",False)
                    or ds.width is None or ds.height is None or ds.width<=0 or ds.height<=0):
                continue
            z+=1
            cache._win_z_by_ds[id(ds)]=z/1024
            bounds=cache._screen_rect_to_fb_xyxy(ds.abs_left,ds.abs_top,ds.width,ds.height,dp_x,dp_y,sx,sy,fh)
            if len(rows)<256: rows.append(bounds)
            self.rounded(tex,integer_rect(bounds),z/1024,max(0,float(getattr(ds,"corner_radius",6) or 0))*sx)
        cache._win_rects_tex=self.target("win_rects",256,1,"rgba32f")
        values=[v for row in rows for v in row]+[0.]*(4*(256-len(rows)))
        self.renderer.native.upload_texture(cache._win_rects_tex,256,1,struct.pack("1024f",*values))

    def stamp_shadows(self, cache, shadows, dp_x, dp_y, sx, sy, fh):
        fw=cache._fb_size[0]
        winmask=getattr(cache,"_win_mask_tex",None) or self.renderer._zero
        for mark in shadows:
            x,y,w,h,ranks,radius,margin,clip,owner,inset=mark[:10]
            bounds=cache._screen_rect_to_fb_xyxy(x,y,w,h,dp_x,dp_y,sx,sy,fh)
            rect=integer_rect(bounds)
            if min(rect[2:])<=0: continue
            sc=None
            if clip is not None:
                sc=integer_rect(cache._screen_rect_to_fb_xyxy(clip[0],clip[1],clip[2]-clip[0],clip[3]-clip[1],dp_x,dp_y,sx,sy,fh))
            if sc is not None and min(sc[2:])<=0: continue
            z=cache._win_z_for_owner(owner)
            blend="min" if inset else "max"
            shape=mark[10] if len(mark)>10 else None
            if shape is not None:
                vertices=[v for px,py,rank in shape for v in ((px-dp_x)*sx,fh-(py-dp_y)*sy,rank/65535.5)]
                self.renderer.native.shape(self.mask_target,struct.pack(f"{len(vertices)}f",*vertices),winmask,z,blend,sc)
            else:
                self.renderer.draw("shadow_gradient",self.mask_target,rect=rect,clip=sc,blend=blend,
                    uRankCorners=tuple(r/65535.5 for r in ranks),uRectSize=rect[2:],
                    uCornerRadius=max(0,radius)*sx,uMargin=margin*sx,uWinMask=winmask,uWinZ=z,uFBSize=(fw,fh))

    def stamp_glows(self, cache, glows, dp_x, dp_y, sx, sy, fw, fh):
        down=max(1,int(Toggles.glow_downscale))
        gw,gh=max(1,fw//down),max(1,fh//down)
        tex=self.target("glow",gw,gh,"rgba16f")
        cache._glow_tex=cache._glow_fbo=tex
        cache._glow_size=(gw,gh)
        cache._glow_tex_empty=not glows
        self.renderer.native.clear_texture(tex,(0,0,0,0))
        gx,gy=gw/max(1.,fw),gh/max(1.,fh)
        tangent=tan(radians(min(80,max(-80,float(Toggles.glow_area_angle)))))
        multiplier=max(1.,1.+abs(tangent)+Toggles.glow_area_spread+Toggles.glow_area_edge_blur) if Toggles.glow_area_light else 1.
        bias=2./65535.5
        for (x,y,w,h,rgb,intensity,_,__,radius,falloff,cr,clip),delta,rank,floor_rank,live,win_z in glows:
            x,y=x+delta[0],y+delta[1]
            bounds=(x,y,x+w,y+h)
            if clip is not None: bounds=intersection(bounds,tuple(v+delta[i%2] for i,v in enumerate(clip)))
            bounds=intersection(bounds,live)
            x,y,right,bottom=bounds
            w,h=right-x,bottom-y
            if w<=0 or h<=0: continue
            expand=radius*multiplier
            b=cache._screen_rect_to_fb_xyxy(x-expand,y-expand,w+expand*2,h+expand*2,dp_x,dp_y,sx,sy,fh)
            rect=integer_rect((b[0]*gx,b[1]*gy,b[2]*gx,b[3]*gy))
            if min(rect[2:])<=0: continue
            debug=Toggles.glow_debug_no_mask
            self.renderer.draw("glow",tex,rect=rect,blend="glow",
                uColor=(*rgb,intensity),uRankLo=0 if debug else max(0,floor_rank-bias),
                uRankHi=1 if debug else rank+bias,uWinZ=1 if debug else win_z,
                uDepthMask=cache._full_mask_tex,uWinMask=getattr(cache,"_win_mask_tex",None),uGlowSize=(gw,gh),
                uRectSize=rect[2:],uCornerRadius=max(0,cr*sx*gx),uRadius=max(1,radius*sx*gx),
                uExpand=max(1,expand*sx*gx),uFalloff=max(0,falloff),
                uAreaLight=bool(Toggles.glow_area_light),uAreaHold=min(.999,max(0,Toggles.glow_area_hold)),
                uAreaSpread=max(0,Toggles.glow_area_spread),uAreaFalloff=max(.01,Toggles.glow_area_falloff),
                uAreaEdgeBlur=max(0,Toggles.glow_area_edge_blur),uAreaTanA=tangent,
                uAreaTopEdge=bool(Toggles.glow_area_top_edge),uAreaEdges=bool(Toggles.glow_area_edges),
                uDebugSolid=bool(Toggles.glow_debug_rects))

    def finalize(self, cache, framebuffer_size):
        if cache._full_mask_fbo is None or not (cache._shadow_rects or cache._glow_rects):
            return
        xform=cache._get_draw_xform()
        dp_x,dp_y,sx,sy,fw,fh=xform
        if cache._fb_size!=(fw,fh):
            self.begin_masks(cache,fw,fh)
        try:
            rebuild,signature=cache._mask_rebuild(fw,fh,dp_x,dp_y,sx,sy)
            if rebuild:
                self.renderer.native.clear_texture(cache._full_mask_tex,(0,0,0,0))
                self.build_windows(cache,xform)
                self.mask_target=cache._full_mask_tex
                self.stamp_shadows(cache,cache._shadow_rects,dp_x,dp_y,sx,sy,fh)
                cache._finalize_retained_marks(dp_x,dp_y,sx,sy,fw,fh,[])
                cache._mask_sig_prev=signature
                self.full_mask_generation += 1
        finally:
            cache._clear_marks()
