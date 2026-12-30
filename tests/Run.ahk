#Requires AutoHotkey v2.0 64-bit
#SingleInstance Off
#Include ..\src\Vision.ahk
#Include ..\src\Pilot.ahk
#Include ..\src\Engine.ahk
#Include ..\src\Windows.ahk
#Include ..\src\Diagnostics.ahk
#Include ..\src\Session.ahk
SetWorkingDir(A_ScriptDir "\..")
DpiAware()
global checks:=0, errors:=0, report:=""
OnExit((*)=>Resources.close())
try {
    Resources.start()
    TestImages()
    TestTransitions()
    TestPilot()
    TestInputs()
    TestPreview()
    TestTiming()
    if A_Args.Length && A_Args[1]="--desktop"
        TestWindow()
} catch as ex {
    Print("ERROR " ex.Message " " ex.Extra " " ex.Stack)
    errors++
}
Print(checks " assertions, " errors " failed")
fout:=FileOpen("build\results.txt","w","UTF-8")
fout.Write(report)
fout.Close()
ExitApp(errors?1:0)

Print(line) {
    global report
    report.=line Chr(10)
    FileAppend(line Chr(10),"*","UTF-8")
}
Check(value,description) {
    global checks,errors
    checks++
    if !value {
        errors++
        Print("FAIL " description)
    }
}
Fixture(name) => Raster.Load(A_WorkingDir "\tests\fixtures\" name (InStr(name,"android")?".png":".jpg"))
Scaled(r,w,h,dx:=0,dy:=0,tw:=0,th:=0) {
    out:=Raster(w,h)
    ; Map the reference image to a different aspect ratio or component zoom.
    DllCall("gdiplus\GdipCreateBitmapFromScan0","int",r.w,"int",r.h,"int",4*r.w,"int",0x22009,"ptr",r.ptr,"ptr*",&src:=0)
    DllCall("gdiplus\GdipCreateBitmapFromScan0","int",w,"int",h,"int",4*w,"int",0x22009,"ptr",out.ptr,"ptr*",&dst:=0)
    DllCall("gdiplus\GdipGetImageGraphicsContext","ptr",dst,"ptr*",&g:=0)
    DllCall("gdiplus\GdipSetInterpolationMode","ptr",g,"int",7)
    DllCall("gdiplus\GdipDrawImageRectI","ptr",g,"ptr",src,"int",dx,"int",dy,"int",tw?tw:w,"int",th?th:h)
    DllCall("gdiplus\GdipDeleteGraphics","ptr",g)
    DllCall("gdiplus\GdipDisposeImage","ptr",src)
    DllCall("gdiplus\GdipDisposeImage","ptr",dst)
    return out
}
Block(r,x,y,w,h,c) {
    loop h {
        ptr:=r.ptr+4*((y+A_Index-1)*r.w+x)
        loop w
            NumPut("uint",c,ptr,(A_Index-1)*4)
    }
}
TestImages() {
    for name,s in Map("lobby","Entrance","menu","Menu","tooltip","Menu","loading","Loading","ready","Countdown",
        "early","Flight","dialog","Dialog","yes","Dialog","finish","Score","return","Return","reward","Rewards","menu2","Menu","dim","Rewards") {
        v:=Vision().read(Fixture(name))
        Check(v.screen=s,name " expected " s ", got " v.screen)
        if InStr("|tooltip|loading|ready|dim|reward|lobby|return|","|" name "|")
            Check(!v.button,name " must not be actionable")
    }
    for name,a in Map("menu",[479,387],"twelve",[903,503],"yes",[395,351],"dialog",[395,351]) {
        v:=Vision().read(Fixture(name))
        Check(v.button && Len2(v.button.x-a[1],v.button.y-a[2])<5,name " target")
    }
    for name,n in Map("early",1,"cloud",5,"eight",8,"almost",8,"twelve",12,"bonus",12) {
        v:=Vision().read(Fixture(name))
        Check(v.raw=n && v.conf>=840,name " milestone " v.raw " confidence " v.conf)
        Check(v.hp=(n=1?3:2),name " health")
    }
    for name,n in Map("android_five",5,"android_eight",8,"android_twelve",12) {
        r:=Fixture(name),z:=Buffer(40,0),v:=Reading()
        DllCall(Resources.Strip,"ptr",r.ptr,"int",r.w,"int",r.h,"ptr",z)
        Vision.gauge(v,z)
        Check(v.raw=n,name " cropped shaft " v.raw " " v.fill " " v.conf " " v.stars)
    }
    a:=Vision().read(Fixture("early"))
    Check(a.ship && Len2(a.ship.x-477,a.ship.y-334)<16,"rocket location")
    ok:=false
    for ring in a.rings
        if Len2(ring.x-558,ring.y-226)<11 && ring.r>45 && ring.r<75
            ok:=true
    Check(ok,"hoop geometry")
    a:=Vision().read(Fixture("cloud")),ok:=false
    for obj in a.hazards
        if Len2(obj.x-445,obj.y-269)<12
            ok:=true
    Check(ok,"daytime cloud")
    for mode in [3,4] {
        r:=Raster(960,536)
        if mode=3 {
            Block(r,110,92,740,345,0x1C389E)
            Block(r,410,200,72,21,0xCCd11F)
            loop 5
                Block(r,413+(A_Index-1)*14,200,5,21,0xFFFFFF)
        } else
            Block(r,480,230,46,46,0x5B5B5B)
        DllCall(Resources.Frame,"ptr",r.ptr,"int",960,"int",536)
        v:=Reading()
        Vision().objects(v,1000)
        Check(v.hazards.Length && v.hazards[1].kind=mode,"night or space obstacle " mode)
    }
    for range in [[210,249],[357,399],[320,344],[252,284],[171,204],[153,416]] {
        r:=Fixture("twelve")
        Block(r,889,range[1],36,range[2]-range[1],range[1]=153?0x7CFF0A:0x262237)
        Check(Vision().read(r).raw!=12,"discontinuous or fake shaft " range[1])
    }
    for wh in [[640,360],[1280,720],[1920,1072],[2560,1440]] {
        for name in ["menu","yes","twelve"] {
            r:=Scaled(Fixture(name),wh[1],wh[2])
            v:=Vision().read(Scaled(r,Round(wh[1]*536/wh[2]),536))
            Check(v.button && (name!="twelve" || v.raw=12),name " at " wh[1] " got " v.screen " " v.raw)
        }
    }
    for w in [858,1300] {
        for k in [.76,.85,.89,.90,.93,1.,1.07,1.19] {
            vis:=Vision(),vis.k:=860
            for name in ["menu","yes","cloud","eight","almost","twelve"] {
                side:=name!="menu" && name!="yes"
                r:=Scaled(Fixture(name),w,536,Round((w-960*k)/(side?1:2)),Round((536-536*k)/(side?1:2)),Round(960*k),Round(536*k))
                v:=vis.read(r)
                expected:=name="twelve"?12:(name="cloud"?5:8)
                Check(v.button && (!side || v.raw=expected),w " zoom " k " " name " got " v.screen " " v.raw " " v.conf " " v.fill)
            }
        }
    }
    for name in ["menu","yes"] {
        r:=Fixture(name)
        Block(r,200,80,500,140,0)
        Check(!Vision().read(r).button,name " missing dialog title")
    }
    Print("Vision fixtures, damaged gauges, cached scale mismatch and resolutions checked")
}
Flight(level:=12) {
    v:=Reading(960,"Flight"),v.button:={x:903,y:503},v.raw:=level,v.conf:=970
    v.fill:=level=12?800:480,v.stars:=level=12?7:1,v.hp:=3
    return v
}
NewEngine(cfg:=0) => Engine(cfg?cfg:Settings(),Results(),(s)=>0)
TestTransitions() {
    v:=Flight(), m:=Multiplier()
    Check(!m.update(v,0) && !m.update(v,0) && !m.update(v,20),"duplicate and short max")
    Check(!m.update(v,280),"gap invalidation")
    v.conf:=600
    Check(!m.update(v,340),"low confidence")
    v.conf:=960,v.stars:=3
    Check(!m.update(v,410),"inactive top star")
    v.stars:=7,v.fill:=230
    Check(!m.update(v,480),"all stars with incorrect fill")
    v.fill:=810
    Check(!m.update(v,550) && m.update(v,600),"validated x12")
    m:=Multiplier()
    m.update(Flight(5),1),m.update(Flight(5),61),m.update(Flight(1),81)
    Check(m.level=5 && !m.verified,"do not regress to x1")
    e:=NewEngine(), cmd:=""
    for a in [[0,"lobby"],[100,"lobby"],[1200,"menu"],[1330,"menu"],[4000,"loading"],[11000,"ready"],
        [19000,"early"],[39000,"cloud"],[45000,"eight"],[53000,"almost"],[53330,"twelve"],[53390,"twelve"],
        [55500,"yes"],[55570,"yes"],[55680,"yes"],[58000,"finish"],[60000,"return"],[61800,"lobby"],
        [61930,"lobby"],[62500,"reward"],[62590,"reward"],[68000,"dim"],[68410,"menu2"],[68540,"menu2"],[68600,"menu2"]] {
        t:=a[1],v:=Vision().read(Fixture(a[2])),p:=e.step(t,v)
        if p.click {
            cmd.=p.click " "
            e.dispatched(p.click,t)
        }
        Check((p.keys="S")=(t=100) || v.screen="Flight","walk/reward guard at " t)
    }
    Check(cmd="START_RACE END_RACE CONFIRM_EXIT START_RACE ","full command order " cmd)
    Check(e.stats.completed=1 && e.stats.success=1 && !e.meter.level && !e.owned,"new race and statistics reset")
    f:=Flight(),d:=Vision().read(Fixture("yes")),e:=NewEngine()
    e.step(10,d)
    Check(!e.step(80,d).click,"unowned Yes")
    e.step(120,f)
    Check(e.step(170,f).click="END_RACE","immediate end")
    e.dispatched("END_RACE",170)
    Check(!e.step(250,f).click,"no duplicate End")
    e.suspend(275,"focus lost")
    Check(!e.step(930,f).click && !e.meter.level && !e.owned,"fresh evidence after resume")
    Check(e.step(1000,f).click="END_RACE","resume only after fresh confirmation")
    c:=Settings(),c.restart:=0,e:=NewEngine(c)
    e.step(0,Flight(1)),e.step(1000,Reading(960,"Score")),e.step(1200,Reading(960,"Rewards"))
    e.step(1300,Reading(960,"Rewards")),e.step(3000,Reading(960,"Menu"))
    menu:=Vision().read(Fixture("menu"))
    e.step(3160,menu)
    Check(e.stats.completed=1 && !e.stats.success && e.state="STOPPED","failure, auto restart off")
    lobby:=Reading(960,"Entrance"),e:=NewEngine()
    loop 115
        e.step((A_Index-1)*50,lobby)
    Check(e.used=3 && e.state="STOPPED" && e.stats.recoveries=2,"bounded S")
    e:=NewEngine(),e.step(0,lobby)
    Check(e.step(80,lobby).keys="S" && !e.step(100,menu).keys,"immediate S release")
    for t in [240,290,340] {
        Check(e.step(t,menu).click="START_RACE" && !e.attempt,"discarded requests leave budget")
    }
    for t in [350,2000,3650] {
        e.dispatched("START_RACE",t)
        Check(!e.step(t+100,menu).click,"click cooldown")
        e.step(t+1450,menu),e.step(t+1601,menu)
    }
    Check(e.state="RECOVERY" && e.stats.recoveries=1,"three actual attempts enter recovery")
    e:=NewEngine(),e.step(0,Reading()),e.step(11000,Reading())
    Check(e.state="RECOVERY" && !e.step(62000,Reading()).keys && e.state="STOPPED","unknown timeout")
    e:=NewEngine(),e.step(0,Reading(960,"Loading")),e.step(36000,Reading(960,"Loading"))
    Check(e.state="LOADING","delayed loading")
    e.step(76000,Reading(960,"Loading"))
    Check(e.state="STOPPED","loading timeout")
    old:=Store.dir,Store.dir:=A_WorkingDir "\build\teststate"
    s:=Results(),s.record(17000,12500),s.record(28000,-1),s.runtime:=45000
    Store.save(s),stored:=Store.load(Results)
    Check(stored.hourly=80 && stored.completed=2 && stored.fastest=17000 && stored.success=1,"persistence and hourly rate")
    Store.save(c)
    Check(!Store.load(Settings).restart,"settings saved")
    Store.dir:=old
    Print("Timers, input ownership, recovery and persistence checked")
}
Mark(x,y,r,kind:=1) => {x:x,y:y,r:r,kind:kind,q:.95}
TestPilot() {
    c:=Settings(),p:=Pilot(c),v:=Flight(1)
    v.ship:=Mark(480,330,17,0),v.rings:=[Mark(550,191,35),Mark(240,277,12)]
    a:=p.step(0,v,0,Decision())
    Check(a.x=1 && a.y=-1 && a.keys="D W","control signs and reachable choice")
    first:=p.lock,p.dispatched(1,-1,1)
    v.rings:=[Mark(553,197,38)]
    p.step(40,v,0,Decision())
    Check(first=p.lock && first.vx>0 && first.growth>0,"track and growth")
    v.ship:=Mark(510,310,17,0)
    p.step(180,v,0,Decision())
    Check(p.gain[1]!=188,"measured response")
    v.rings:=[]
    Check(!p.step(450,v,0,Decision()).target,"abandon missed ring")
    v.ship:=0
    Check(!p.step(700,v,0,Decision()).keys,"lost ship")
    v.ship:=Mark(480,330,17,0),v.hp:=1,v.rings:=[Mark(500,354,54)],v.hazards:=[Mark(482,289,47,2)]
    a:=Pilot(c).step(0,v,0,Decision())
    Check(a.reason="Avoid hazard" && a.y=-1,"low health hazard avoidance")
    c.avoidance:=0
    Check(Pilot(c).step(0,v,0,Decision()).y!=-1,"avoidance sensitivity")
}
class FakeClient {
    ok:=true
    aimed:=true
    moves:=0
    events:=""
    valid(r) => this.ok
    owns(pt) => this.ok
    cursor(pt) => this.aimed
    move(pt) {
        this.moves++
        return this.aimed
    }
    send(k,d) {
        this.events.=k (d?"+":"-")
    }
}
TestInputs() {
    r:={x:-1800,y:84,w:1600,h:900},v:=Reading(960,"Menu"),v.button:={x:480,y:268}
    for scale in [1,1.25,1.5,2] {
        r.w:=1600*scale,r.h:=900*scale
        pt:=Client.point(r,v,v.button)
        Check(pt.x=r.x+800*scale && pt.y=r.y+Round(450*scale),"physical monitor " scale)
    }
    for hold in [50,75,100] {
        d:=FakeClient(),c:=Settings(),c.hold:=hold,e:=NewEngine(c)
        ctl:=Controls(d,c,(s)=>0),p:=Decision(),p.click:="START_RACE"
        ctl.apply(e,p,v,r,0,140)
        Check(d.moves=0 && !e.attempt,"stale request")
        ctl.apply(e,p,v,r,160,169)
        Check(d.moves=1 && d.events="","move before dispatch")
        ctl.apply(e,p,v,r,180,185)
        ctl.tick(185+hold-1)
        Check(d.events="LButton+" && e.attempt=1,"separate down " hold)
        ctl.tick(185+hold)
        Check(d.events="LButton+LButton-","separate up " hold)
        ctl.apply(e,p,v,r,620,625),d.aimed:=false
        ctl.apply(e,p,v,r,650,655)
        Check(!ctl.request && e.attempt=1,"discard changed pointer")
        d.aimed:=true,ctl.apply(e,p,v,r,1000,1010),ctl.apply(e,p,v,r,1020,1025)
        ctl.cancel("manual",true)
        Check(!ctl.mouse && !ctl.active && d.events="LButton+LButton-LButton+LButton-","stop during click")
    }
    d:=FakeClient(),c:=Settings(),e:=NewEngine(c),ctl:=Controls(d,c,(s)=>0)
    p:=Decision(),p.keys:="S D",ctl.apply(e,p,v,r,10,20)
    Check(ctl.held.Count=2,"diagonal dispatched")
    d.ok:=false,ctl.apply(e,p,v,r,25,30)
    Check(ctl.held.Count=0 && InStr(d.events,"S-") && InStr(d.events,"D-"),"focus release")
    d.ok:=true,ctl.apply(e,p,v,r,100,115),ctl.tick(280)
    Check(!ctl.held.Count,"deadman expiry")
    d:=FakeClient(),c:=Settings(),c.dry:=1,ctl:=Controls(d,c,(s)=>0)
    p.click:="START_RACE",ctl.apply(e,p,v,r,1,2)
    Check(!d.moves && d.events="","detection-only")
    g:=Gate()
    Check(!g.ready(0,r,"Menu") && !g.ready(499,r,"Menu") && g.ready(500,r,"Menu"),"verified stable HUD")
    g.interrupt()
    Check(!g.ready(970,r,"Menu") && !g.ready(1600,r,"Unknown") && !g.ready(1660,r,"Menu") && g.ready(1750,r,"Menu"),"auto resume")
    g.stop()
    Check(!g.ready(3000,r,"Menu") && !g.ready(4000,r,"Menu"),"manual stop latches")
    Print("Dispatch, DPI, F9 cleanup, focus and dry run checked")
}
TestTiming() {
    frames:=[]
    for n in ["early","cloud","eight","almost","twelve","bonus"]
        frames.Push(Fixture(n))
    detector:=Vision(), sum:=0
    t:=Tick()
    loop 120 {
        v:=detector.read(frames[Mod(A_Index-1,6)+1])
        sum+=v.raw
    }
    ms:=Tick()-t
    Print(Format("Flight analysis only, 120 fixtures in {:.2f} ms, {:.2f} FPS",ms,120000/ms))
    Check(sum=920,"benchmark reads all milestones")
}
TestPreview() {
    old:=Store.dir,Store.dir:=A_WorkingDir "\build\teststate"
    r:=Fixture("early"),surf:=Surface(960,536)
    DllCall("RtlMoveMemory","ptr",surf.ptr,"ptr",r.ptr,"uptr",r.data.Size)
    d:=Diagnostics(),c:=Settings(),e:=NewEngine(c),v:=Vision().read(surf)
    fake:={engine:e,ctrl:Controls(FakeClient(),c,(s)=>0),rect:{x:-10,y:15,w:1920,h:1072},fps:45}
    p:=e.step(0,v,10)
    d.event("Diagnostic test")
    d.frame(5,v,p,fake,3,7)
    d.flush()
    Check(InStr(FileRead(d.path),"Tracking ring"),"diagnostic capture")
    view:=Preview()
    view.render(surf,v,p,"FLYING","D W")
    view.save()
    Check(FileExist(Store.dir "\Snapshots\*.png"),"annotated image")
    Store.dir:=old
}
TestWindow() {
    win:=Gui("+AlwaysOnTop","Local input verification")
    win.BackColor:="22AAFF",win.Show("x30 y30 w720 h410")
    Sleep(130)
    d:=Client(win.Hwnd), r:=d.rect(), a:=Surface(942,536)
    a.grab(r)
    Check((NumGet(a.ptr,(268*942+471)*4,"uint")&0xFFFFFF)=0x22AAFF,"GDI desktop capture")
    pt:=Client.point(r,Reading(960),{x:480,y:268})
    if !d.focused() || !d.owns(pt)
        throw Error("Interactive test window is unavailable")
    Check(d.move(pt) && d.cursor(pt),"native cursor alignment")
    times:=[]
    onDown:=(*)=>times.Push(Tick())
    onUp:=(*)=>times.Push(Tick())
    OnMessage(0x201,onDown),OnMessage(0x202,onUp)
    try {
        for hold in [50,75,100] {
            times.Length:=0
            if !d.focused() || !d.owns(pt) || !d.cursor(pt)
                throw Error("Native click target changed")
            d.send("LButton",true)
            try Sleep(hold)
            finally d.send("LButton",false)
            Sleep(550)
            elapsed:=times.Length=2?times[2]-times[1]:0
            Print("Native test window · " hold " ms requested, " Round(elapsed,1) " ms observed")
            Check(elapsed>=hold-18 && elapsed<=hold+100,"native mouse sequence")
        }
    } finally {
        OnMessage(0x201,onDown,0),OnMessage(0x202,onUp,0)
        win.Destroy()
    }
}
