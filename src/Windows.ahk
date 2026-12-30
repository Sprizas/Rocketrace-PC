DpiAware() {
    try DllCall("SetThreadDpiAwarenessContext","ptr",-4,"ptr")
    catch
        DllCall("SetProcessDPIAware")
}
class Client {
    __New(id) {
        this.id:=id,this.pid:=WinGetPID(id)
    }
    static list() {
        clients:=[]
        for hwnd in WinGetList() {
            try {
                if RegExMatch(WinGetProcessName(hwnd),"i)^(RobloxPlayerBeta|RobloxPlayer|Windows10Universal)\.exe$") && InStr(WinGetTitle(hwnd),"Roblox")
                    clients.Push(Client(hwnd))
            }
        }
        return clients
    }
    alive() {
        id:=this.id
        return DllCall("IsWindow","ptr",id) && DllCall("GetWindowThreadProcessId","ptr",id,"uint*",&pid2:=0) && pid2=this.pid
    }
    focused() => this.alive() && DllCall("GetForegroundWindow","ptr")=this.id && !DllCall("IsIconic","ptr",this.id)
    rect() {
        rc:=Buffer(16,0),origin:=Buffer(8,0)
        if !DllCall("GetClientRect","ptr",this.id,"ptr",rc) || !DllCall("ClientToScreen","ptr",this.id,"ptr",origin)
            throw Error("Client rectangle unavailable")
        return {x:NumGet(origin,0,"int"),y:NumGet(origin,4,"int"),w:NumGet(rc,8,"int"),h:NumGet(rc,12,"int")}
    }
    static same(a,b) => a && b && a.x=b.x && a.y=b.y && a.w=b.w && a.h=b.h
    valid(r) => this.focused() && Client.same(r,this.rect())
    static point(rect,v,btn) {
        x:=rect.x+Round(btn.x*rect.w/v.w),y:=rect.y+Round(btn.y*rect.h/536)
        if x<=rect.x || y<=rect.y || x>=rect.x+rect.w || y>=rect.y+rect.h
            throw Error("Button outside selected client")
        return {x:x,y:y}
    }
    owns(pt) {
        packed:=(pt.x & 0xFFFFFFFF) | (pt.y<<32)
        h:=DllCall("WindowFromPoint","int64",packed,"ptr")
        return h && DllCall("GetAncestor","ptr",h,"uint",2,"ptr")=this.id
    }
    cursor(pt) {
        b:=Buffer(8)
        return DllCall("GetCursorPos","ptr",b) && Abs(NumGet(b,0,"int")-pt.x)<=2 && Abs(NumGet(b,4,"int")-pt.y)<=2
    }
    move(pt) => this.owns(pt) && DllCall("SetCursorPos","int",pt.x,"int",pt.y) && this.cursor(pt)
    send(key,down) {
        ; 64-bit INPUT union begins at offset 8.
        event:=Buffer(40,0)
        if key="LButton"
            NumPut("uint",down?2:4,event,20)
        else {
            scan:=GetKeySC(key)
            if !scan
                throw Error("Unmapped key " key)
            flags:=8 | (down?0:2) | ((scan&256)?1:0)
            NumPut("uint",1,event),NumPut("ushort",scan&255,"uint",flags,event,10)
        }
        if DllCall("SendInput","uint",1,"ptr",event,"int",40)!=1
            throw Error("Windows rejected " key (down?" down":" up"))
    }
}
class Surface {
    __New(w,h) {
        this.w:=w,this.h:=h,bi:=Buffer(40,0)
        NumPut("uint",40,"int",w,"int",-h,"ushort",1,"ushort",32,bi)
        this.dc:=DllCall("CreateCompatibleDC","ptr",0,"ptr")
        this.handle:=DllCall("CreateDIBSection","ptr",this.dc,"ptr",bi,"uint",0,"ptr*",&ptr:=0,"ptr",0,"uint",0,"ptr")
        if !ptr || !this.dc
            throw Error("Cannot allocate frame buffer")
        this.ptr:=ptr,this.old:=DllCall("SelectObject","ptr",this.dc,"ptr",this.handle,"ptr")
        DllCall("SetStretchBltMode","ptr",this.dc,"int",4)
        DllCall("SetBrushOrgEx","ptr",this.dc,"int",0,"int",0,"ptr",0)
    }
    grab(rect) {
        dc:=DllCall("GetDC","ptr",0,"ptr")
        if !dc
            throw Error("No display DC")
        try {
            if !DllCall("StretchBlt","ptr",this.dc,"int",0,"int",0,"int",this.w,"int",this.h,"ptr",dc,
                "int",rect.x,"int",rect.y,"int",rect.w,"int",rect.h,"uint",0x00CC0020)
                throw Error("Screen capture failed")
            DllCall("GdiFlush")
        } finally DllCall("ReleaseDC","ptr",0,"ptr",dc)
        return this
    }
    __Delete() {
        if this.HasOwnProp("old")
            DllCall("SelectObject","ptr",this.dc,"ptr",this.old)
        if this.HasOwnProp("handle")
            DllCall("DeleteObject","ptr",this.handle)
        if this.HasOwnProp("dc")
            DllCall("DeleteDC","ptr",this.dc)
    }
}

class Controls {
    __New(dev,cfg,logger) {
        this.dev:=dev,this.cfg:=cfg,this.log:=logger,this.held:=Map(),this.mouse:=false
        this.due:=0,this.expiry:=0,this.request:=0,this.active:=true,this.cool:=0
        this.status:="",this.actions:=""
    }
    keys() {
        s:=""
        for k in this.held
            s.=" " k
        return Trim(s)
    }
    send(k,down) {
        if !this.cfg.dry {
            this.dev.send(k,down)
            this.actions.=k (down?" down ":" up ")
        }
    }
    clearKeys(keep:="") {
        failure:=0
        for key in this.held.Clone() {
            if InStr(" " keep " "," " key " ")
                continue
            try {
                this.send(key,false)
                this.held.Delete(key)
            } catch as e
                failure:=e
        }
        if failure
            throw failure
    }
    releaseMouse() {
        if this.mouse {
            this.send("LButton",false)
            this.mouse:=false
        }
    }
    tick(t) {
        if this.mouse && t>=this.due
            this.releaseMouse()
        if this.held.Count && t>=this.expiry
            this.clearKeys()
        if this.request && t-this.request.t>125
            this.discard("stale click request")
    }
    discard(reason) {
        if this.request {
            this.status:="Click discarded · " this.request.kind " · " reason
            this.request:=0
            this.log.Call(this.status)
        }
    }
    cancel(why,permanent:=false) {
        if permanent
            this.active:=false
        try this.releaseMouse()
        finally {
            try this.clearKeys()
            finally this.discard(why)
        }
    }
    ; Called only in the short, non-interruptible dispatch section. Cursor move
    ; and down require separate captures. No future keypresses are enqueued.
    apply(e,p,v,rect,captured,t) {
        if !this.active || this.cfg.dry
            return
        if t-captured>125 || t>=p.deadline {
            this.cancel("stale frame")
            return
        }
        if !this.dev.valid(rect) {
            this.cancel("focus or geometry changed")
            return
        }
        this.tick(t)
        if this.mouse
            return
        this.expiry:=Min(captured+175,p.deadline)
        this.clearKeys(p.keys)
        if p.keys {
            for k in StrSplit(p.keys," ") {
                if !this.held.Has(k) {
                    if !this.dev.valid(rect) {
                        this.cancel("key recipient changed")
                        return
                    }
                    this.held[k]:=true
                    this.send(k,true)
                }
            }
        }
        e.pilot.dispatched(p.x,p.y,t)
        if !p.click || !v.button {
            this.discard("button changed")
            if p.park && !e.parked {
                pt:=Client.point(rect,v,{x:v.w*.83,y:402})
                e.parked:=this.dev.move(pt)
            }
            return
        }
        if t<this.cool
            return
        pt:=Client.point(rect,v,v.button)
        if this.request {
            req:=this.request
            if req.kind!=p.click || req.race!=e.race || !Client.same(rect,req.rect)
                || !this.dev.cursor(pt) || !this.dev.owns(pt) || !this.dev.valid(rect) {
                this.discard("cursor or target changed")
                this.cool:=t+150
                return
            }
            if captured<=req.t
                return
            this.mouse:=true,this.due:=t+this.cfg.hold
            this.send("LButton",true)
            this.request:=0,this.cool:=t+400
            e.dispatched(p.click,t)
            this.status:="Click dispatched · " p.click " · " pt.x "," pt.y " · attempt " e.attempt
            this.log.Call(this.status)
            return
        }
        this.request:={kind:p.click,x:pt.x,y:pt.y,t:t,race:e.race,rect:rect}
        this.status:="Click requested · " p.click " · " pt.x "," pt.y
        this.log.Call(this.status)
        if !this.dev.move(pt) {
            this.discard("recipient covered or cursor did not arrive")
            this.cool:=t+250
        }
    }
}

; Focus/size recovery is independent of race and restart settings.
class Gate {
    __New() {
        this.rect:=0,this.stableSince:=-1,this.verified:="",this.count:=0,this.locked:=false
    }
    interrupt() {
        this.rect:=0,this.verified:="",this.count:=0
    }
    stop() {
        this.interrupt()
        this.locked:=true
    }
    ready(t,r,s) {
        if this.locked
            return false
        if !Client.same(this.rect,r) {
            this.rect:=r,this.stableSince:=t,this.verified:="",this.count:=0
        }
        if s="Unknown" || s!=this.verified
            this.count:=0
        this.verified:=s,this.count++
        return s!="Unknown" && t-this.stableSince>=500 && this.count>=2
    }
}
