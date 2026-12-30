; Pixel geometry is in a 536-high analysis image. All client transforms
; use its actual width and the geometry from the SAME capture.
Tick() {
    static freq := 0
    if !freq
        DllCall("QueryPerformanceFrequency", "int64*", &freq)
    DllCall("QueryPerformanceCounter", "int64*", &n:=0)
    return n*1000.0/freq
}

class Raster {
    __New(w,h) {
        this.w:=w, this.h:=h, this.data:=Buffer(w*h*4,0)
    }
    ptr => this.data.Ptr
    static Load(path) {
        if DllCall("gdiplus\GdipCreateBitmapFromFile","wstr",path,"ptr*",&im:=0)
            throw Error("Image load failed",,path)
        try {
            DllCall("gdiplus\GdipGetImageWidth","ptr",im,"uint*",&w:=0)
            DllCall("gdiplus\GdipGetImageHeight","ptr",im,"uint*",&h:=0)
            r:=Raster(w,h), rect:=Buffer(16,0), info:=Buffer(32,0)
            NumPut("int",w,"int",h,rect,8)
            NumPut("int",w,"int",h,"int",4*w,"int",0x26200A,"ptr",r.ptr,info)
            if DllCall("gdiplus\GdipBitmapLockBits","ptr",im,"ptr",rect,"uint",5,"int",0x26200A,"ptr",info)
                throw Error("Cannot decode " path)
            DllCall("gdiplus\GdipBitmapUnlockBits","ptr",im,"ptr",info)
            return r
        } finally DllCall("gdiplus\GdipDisposeImage","ptr",im)
    }
}

class Resources {
    static start() {
        this.temp:=""
        root:=A_WorkingDir
        if A_IsCompiled {
            root:=A_Temp "\RocketRace-" DllCall("GetCurrentProcessId") "-" Random(10000000,99999999)
            if FileExist(root)
                throw Error("Temporary folder already exists")
            DirCreate(root "\assets")
            this.temp:=root
            FileInstall "build\Pixels.dll", root "\Pixels.dll"
            FileInstall "assets\confirm.png", root "\assets\confirm.png"
            FileInstall "assets\end.png", root "\assets\end.png"
            FileInstall "assets\icons.png", root "\assets\icons.png"
            FileInstall "assets\loading.png", root "\assets\loading.png"
            FileInstall "assets\menu.png", root "\assets\menu.png"
            FileInstall "assets\no.png", root "\assets\no.png"
            FileInstall "assets\pack.png", root "\assets\pack.png"
            FileInstall "assets\pad.png", root "\assets\pad.png"
            FileInstall "assets\ready.png", root "\assets\ready.png"
            FileInstall "assets\return.png", root "\assets\return.png"
            FileInstall "assets\reward.png", root "\assets\reward.png"
            FileInstall "assets\rocket.png", root "\assets\rocket.png"
            FileInstall "assets\score.png", root "\assets\score.png"
            FileInstall "assets\start.png", root "\assets\start.png"
            FileInstall "assets\wasd.png", root "\assets\wasd.png"
            FileInstall "assets\yes.png", root "\assets\yes.png"
            FileInstall "assets\zero.png", root "\assets\zero.png"
        }
        f:=root (A_IsCompiled ? "" : "\build") "\Pixels.dll"
        this.module:=DllCall("LoadLibraryExW","str",f,"ptr",0,"uint",0x900,"ptr")
        if !this.module
            throw Error("Missing pixel helper. Run build.bat first.",,f)
        for name in StrSplit("Pattern Frame Area Match Strip Shaft Objects"," ")
            this.%name%:=DllCall("GetProcAddress","ptr",this.module,"astr",name,"ptr")
        this.gdip:=DllCall("LoadLibraryW","str","gdiplus","ptr")
        input:=Buffer(24,0), NumPut("uint",1,input)
        if DllCall("gdiplus\GdiplusStartup","ptr*",&token:=0,"ptr",input,"ptr",0)
            throw Error("GDI+ unavailable")
        this.token:=token, this.names:=Map()
        for i,name in StrSplit("confirm end icons loading menu no pack pad ready return reward rocket score start wasd yes zero"," ") {
            rr:=Raster.Load(root "\assets\" name ".png")
            this.names[name]:=i
            if !DllCall(this.Pattern,"int",i,"ptr",rr.ptr,"int",rr.w,"int",rr.h)
                throw Error("Invalid template " name)
        }
    }
    static close(*) {
        if this.HasOwnProp("token")
            DllCall("gdiplus\GdiplusShutdown","ptr",this.token)
        if this.HasOwnProp("module")
            DllCall("FreeLibrary","ptr",this.module)
        if this.HasOwnProp("temp") && this.temp!=""
            try DirDelete(this.temp,true)
    }
}

class Reading {
    __New(w:=960, screen:="Unknown") {
        this.w:=w, this.screen:=screen, this.button:=0, this.hp:=-1, this.ship:=0
        this.rings:=[], this.hazards:=[], this.park:=false, this.hash:=0, this.k:=1000
        this.raw:=0, this.conf:=0, this.fill:=0, this.stars:=0, this.bar:=0
    }
    done(screen,k,point:=0) {
        this.screen:=screen, this.button:=point, this.k:=k
        return this
    }
}

class Vision {
    __New(sensitivity:=100) {
        this.sense:=sensitivity, this.xy:=Buffer(8,0), this.z:=Buffer(40,0), this.marks:=Buffer(640)
        this.scales:=[1000,960,1040,910,1090,860,1150,800,1220,740,1300,680,1380,620]
        this.k:=1000, this.launched:=false, this.last:="", this.ticks:=0, this.departures:=0, this.testHash:=0
    }
    area(mode,x,y,x2,y2) => DllCall(Resources.Area,"int",mode,"int",x,"int",y,"int",x2,"int",y2)
    find(name,x,y,k,dx:=12,dy:=12) {
        score:=DllCall(Resources.Match,"int",Resources.names[name],"int",Round(x),"int",Round(y),
            "int",k,"int",dx,"int",dy,"ptr",this.xy)
        return {q:score,x:NumGet(this.xy,0,"int"),y:NumGet(this.xy,4,"int")}
    }
    color(b,k,green) {
        w:=Round(.041*k), h:=Round(.013*k)
        return this.area(green?2:3,b.x-w,b.y-h,b.x+w,b.y+h)>175
    }
    static gauge(v,b) {
        v.fill:=NumGet(b,0,"int"), v.conf:=NumGet(b,4,"int"), v.stars:=NumGet(b,8,"int")
        x:=NumGet(b,12,"int"),y:=NumGet(b,16,"int"),r:=NumGet(b,20,"int"),d:=NumGet(b,24,"int")
        if d>y
            v.bar:={x:x,y:y,r:r,b:d}
        ; Contradictory observations require reacquisition, never a downgrade to x1.
        if v.conf<800
            return
        switch v.stars {
            case 0: v.raw:=v.fill<=350?1:0
            case 1: v.raw:=v.fill>=210 && v.fill<630?5:0
            case 3: v.raw:=v.fill>=460?8:0
            case 7: v.raw:=v.fill>=770?12:0
        }
    }
    objects(v,k) {
        count:=DllCall(Resources.Objects,"int",this.sense,"int",k,"ptr",this.marks)
        loop count {
            j:=(A_Index-1)*20, p:=this.marks
            a:={x:NumGet(p,j,"int"),y:NumGet(p,j+4,"int"),r:NumGet(p,j+8,"int"),
                q:NumGet(p,j+12,"int")/1000,kind:NumGet(p,j+16,"int")}
            if !a.kind
                v.ship:=a
            else if a.kind=1
                v.rings.Push(a)
            else
                v.hazards.Push(a)
        }
    }
    read(r) {
        this.ticks++
        v:=Reading(r.w), w:=r.w, m:=w//2
        v.hash:=DllCall(Resources.Frame,"ptr",r.ptr,"int",w,"int",r.h,"uint")
        if !v.hash
            throw Error("Unsupported analysis frame")
        order:=[this.k]
        for k in this.scales
            if k!=this.k
                order.Push(k)
        this.classify(v,w,m,order)
        this.last:=v.screen
        if v.screen="Flight"
            this.launched:=true
        else if v.screen!="Unknown" && v.screen!="Dialog"
            this.launched:=false
        if v.screen!="Countdown"
            this.departures:=0
        if v.screen!="Unknown"
            this.k:=v.k
        return v
    }
    classify(v,w,m,order) {
        partial:=0
        if this.area(1,m+10,295,m+215,410)>14 {
            for k in order {
                no:=this.find("no",m+.084*k,268+.083*k,k,18,19)
                if no.q<590
                    continue
                title:=this.find("confirm",no.x-.084*k,no.y-.173*k,k,20,20)
                yes:=this.find("yes",no.x-.169*k,no.y,k,19,14)
                if title.q>530 || (yes.q>605 && this.color(yes,k,true))
                    partial:=k
                ok:=title.q>570 && yes.q>575 && this.color(yes,k,true) && this.color(no,k,false)
                if ok
                    return v.done("Dialog",k,yes)
            }
        }
        if partial
            return v.done("Dialog",partial)
        if DllCall(Resources.Shaft,"ptr",this.z)>660
            Vision.gauge(v,this.z)
        if v.bar && v.conf>=700 {
            k:=Round((v.bar.b-v.bar.y)*1000/257), u:=k/1000
            btn:=0
            for scale in [k,k-25,k+25,k-50,k+50] {
                endBtn:=this.find("end",w-.057*scale,536-.033*scale,scale,22,17)
                if endBtn.q>620 && this.color(endBtn,scale,false) {
                    btn:=endBtn
                    break
                }
            }
            hp:=0, y:=536-35*u, rr:=15*u
            for dir in [-1,0,1] {
                x:=m+dir*58*u
                if this.area(5,x-rr,y-rr,x+rr,y+rr)>226
                    hp++
            }
            if btn || (hp && v.conf>825 && this.last="Flight") {
                v.hp:=hp
                if v.fill<32 && !this.launched {
                    zero:=this.find("zero",m,62*u,k,9,13)
                    ready:=this.find("ready",163*u,262,k,38,40)
                    if zero.q>720 || (zero.q>560 && (ready.q>535 || this.find("wasd",163*u,268+115*u,k,36,35).q>565)) {
                        this.departures:=0
                        return v.done("Countdown",k)
                    }
                    ; A single bad zero match during the launch animation cannot enable keys.
                    if this.testHash!=v.hash
                        this.departures++,this.testHash:=v.hash
                    if this.departures<4
                        return v.done("Countdown",k)
                }
                this.objects(v,k)
                return v.done("Flight",k,btn)
            }
        }
        dim:=this.area(0,m-188,155,m+188,393)<171
        if dim {
            for k in order
                if this.find("reward",m,268-.082*k,k,17,22).q>545
                    return v.done("Rewards",k)
        }
        if dim || this.area(4,m-175,170,m+175,374)>327 {
            menu:=0
            for k in order {
                a:=this.find("menu",m-.142*k,268-.153*k,k,21,24)
                if a.q<565
                    continue
                menu:=k
                b:=this.find("start",a.x+.141*k,a.y+.272*k,k,20,22)
                if !dim && b.q>565 && this.color(b,k,true)
                    return v.done("Menu",k,b)
            }
            if menu {
                v.park:=!dim
                return v.done(dim ? "Rewards" : "Menu",menu)
            }
        }
        ; Interleave infrequent full searches with a fast path at the last scale.
        scales:=[this.k,this.scales[1+Mod(this.ticks,14)]]
        for k in scales {
            u:=k/1000
            if this.find("loading",m,111,k,21,46).q>605
                return v.done("Loading",k)
            if this.find("return",m,313,k,24,46).q>605
                return v.done("Return",k)
            if this.find("score",m+68*u,536-71*u,k,50,33).q>610
                return v.done("Score",k)
            if this.find("pack",m,536-56*u,k,15,20).q>610 && this.find("icons",51*u,229,k,19,50).q>540 {
                if (this.area(6,m-430,200,m+430,482)>4 && this.area(5,m-430,200,m+430,482)>3)
                    || this.find("pad",m-287,365,1000,113,80).q>465
                    || this.find("rocket",m+292,294,1000,120,90).q>475
                    return v.done("Entrance",k)
            }
        }
    }
}
