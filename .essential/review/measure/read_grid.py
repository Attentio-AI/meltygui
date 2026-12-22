"""Read the same grid of named @gui calls through each trial's own interface.
One hidden GL host, identical drawing, then force only the reader or shift the grid.
"""
import json
from pathlib import Path
import runpy
from statistics import median
import sys
from time import perf_counter_ns
from editor_host import Host
from meltygui import LiveDict, gui, imgui

case = sys.argv[1]
if case == "A13":
    from meltygui.core.rendering.rendered import Scene
elif case == "A14":
    shown = runpy.run_path("examples/color_pairs.py")["shown"]
elif case == "F13":
    from meltygui import where
elif case in ("F14","F15","Bulk"):
    from meltygui import shown

clock = perf_counter_ns
seen, raw, send = [], [], []
items = [{"i":i} for i in range(512)]


@gui(listen=())
def chip(input_value, name=""):
    imgui.get_window_draw_list().add_rect_filled(0,0,10,10,(1.,1.,1.,1.))


@gui(listen=(), no_save=("marks",))
def bank(input_value, marks: LiveDict, shift=0):
    cells = []
    for i,item in enumerate(input_value):
        chip(item, name=str(i), left=4+(i%32)*15+shift, top=4+i//32*15, width=10., height=10.)
        if case == "A15":
            cells.append(tuple(imgui.get_item_rect_min()))
    if case == "A15":
        marks["drawn"] = cells


@gui(listen=())
def reader(input_value, tick=0, published=None, cache=None):
    t = clock()
    if case == "A13":
        cells = [item.origin for item in Scene(cache,bank).views(chip)]
    elif case == "A14":
        cells = [rect[:2] for _,rect in shown(input_value,cache)]
    elif case == "A15":
        cells = list(published["drawn"])
    elif case == "F13":
        cells = [(p.x,p.y) for item in input_value for p in where(item,chip)]
    elif case == "F14":
        cells = [p.rect[:2] for p in shown(bank).parts.values()]
    elif case == "F15":
        cells = [p.box()[:2] for item in input_value for p in shown(item,chip)]
    elif case == "Bulk":
        cells = [p.box()[:2] for p in shown(input_value, bank)[0].parts().values()]
    else:
        cells = []
    raw.append((clock()-t)/1e6)
    seen.append(cells)


@gui(listen=())
def root(input_value, tick=0, shift=0):
    t = clock()
    _, _, state = bank(input_value, shift=shift, left=0., top=0., width=500., height=256., return_extras=True)
    send.append((clock()-t)/1e6)
    reader(input_value, tick=tick, published=state.marks if case=="A15" else None,
           left=0., top=0., width=500., height=256.)


def measure(n):
    host = Host(root, input_value=items[:n], width=600., height=400., left=0., top=0.)
    try:
        row={}
        for changed in (False,True):
            times, reads, bank_ms = [], [], []
            for k in range(36):
                delta = k%2 if changed else 0
                before=len(raw)
                start=clock()
                host.frame(tick=1+k+100*changed,shift=delta)
                dt=(clock()-start)/1e6
                assert len(raw)==before+1,(case,n,k,len(raw)-before,host.result)
                if case!="Control":
                    cells=seen[-1]
                    want={(float(4+(i%32)*15+delta),float(4+i//32*15)) for i in range(n)}
                    assert len(cells)==n and set(cells)==want,(case,k,len(cells),cells[:3],list(want-set(cells))[:3])
                if k>=6:
                    times.append(dt)
                    reads.append(raw[-1])
                    bank_ms.append(send[-1])
            row["move" if changed else "read"]=[round(median(v),4) for v in (reads,bank_ms,times)]
        for _ in range(3):host.frame()
        before=host.cache.executor.runs
        for _ in range(10):host.frame()
        row["rest"]=host.cache.executor.runs-before
        return row
    finally:
        host.close()


if __name__=="__main__":
    out={n:measure(n) for n in (16,512)}
    print(json.dumps(out))
    Path(sys.argv[2]).write_text(json.dumps(out))
