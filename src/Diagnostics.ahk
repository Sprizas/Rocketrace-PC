class Diagnostics {
    __New() {
        this.lines:="",this.text:="",this.count:=0,this.dirty:=false
        this.path:=Store.dir "\Diagnostics.csv"
        this.header:="time,ms,event,state,screen,client_rect,analysis_width,fps,capture_ms,analysis_ms,ship_x_y_r_q,rings,target_x_y_r_q,obstacles_x_y_r_q,health,raw,level,fill_permille,confidence_permille,stars,bar_rect,requested,held,dispatched,button_client,click_status,attempt,latency_model,gain_x,gain_y,decision"
        this.lastShot:=-5000
    }
    stamp() => FormatTime(,"yyyy-MM-dd HH:mm:ss") "." A_MSec
    event(s) {
        s:=StrReplace(StrReplace(s,","," /"),Chr(10)," ")
        this.text:=SubStr(this.text FormatTime(,"HH:mm:ss") "   " s Chr(13) Chr(10),-10000)
        this.dirty:=true
        this.lines.=this.stamp() "," Round(Tick()) "," s Chr(13) Chr(10)
    }
    mark(z) => z ? z.x ":" z.y ":" z.r ":" Round(z.q,2) : ""
    frame(t,v,p,live,cap,ms) {
        e:=live.engine,c:=live.ctrl,r:=live.rect
        h:=""
        for z in v.hazards
            h.=z.kind ":" this.mark(z) " "
        bar:=v.bar, btn:=v.button
        this.lines.=this.stamp() "," Round(t) ",frame," e.state "," v.screen "," r.x ":" r.y ":" r.w ":" r.h "," v.w "," live.fps
            . "," Round(cap,2) "," Round(ms,2) "," this.mark(v.ship) "," v.rings.Length "," this.mark(p.target) "," h "," v.hp "," v.raw
            . "," e.meter.level "," v.fill "," v.conf "," v.stars "," (bar?bar.x ":" bar.y ":" bar.r ":" bar.b:"") "," p.keys " " p.click
            . "," c.keys() "," c.actions "," (btn?btn.x ":" btn.y:"") "," StrReplace(c.status,",",":") "," e.attempt
            . "," Round(e.pilot.latency,2) "," Round(e.pilot.gain[1],1) "," Round(e.pilot.gain[2],1) "," p.reason Chr(13) Chr(10)
        c.actions:="",c.status:=""
    }
    flush() {
        if !this.lines
            return
        DirCreate(Store.dir)
        f:=this.path
        if FileExist(f) && FileGetSize(f)>8*1024*1024
            FileMove(f,f ".previous",1)
        if !FileExist(f)
            FileAppend(this.header Chr(13) Chr(10),f,"UTF-8")
        FileAppend(this.lines,f,"UTF-8")
        this.lines:=""
    }
    export() {
        this.flush()
        out:=FileSelect("S16",A_Desktop "\RocketRace-" A_Now ".csv","Export diagnostics","CSV (*.csv)")
        if out!=""
            FileCopy(this.path,out,1)
    }
}

class Preview extends Surface {
    __New() {
        super.__New(636,322)
    }
    shape(color,x,y,r,b,kind:=0) {
        dc:=this.dc, pen:=DllCall("CreatePen","int",0,"int",2,"uint",color,"ptr")
        old:=DllCall("SelectObject","ptr",dc,"ptr",pen,"ptr")
        x:=this.ox+x*this.k,y:=this.oy+y*this.k,r:=this.ox+r*this.k,b:=this.oy+b*this.k
        if kind=2 {
            DllCall("MoveToEx","ptr",dc,"int",x,"int",y,"ptr",0)
            DllCall("LineTo","ptr",dc,"int",r,"int",b)
        } else
            DllCall(kind?"Rectangle":"Ellipse","ptr",dc,"int",x,"int",y,"int",r,"int",b)
        DllCall("SelectObject","ptr",dc,"ptr",old)
        DllCall("DeleteObject","ptr",pen)
    }
    circle(a,c) => this.shape(c,a.x-a.r,a.y-a.r,a.x+a.r,a.y+a.r)
    render(src,v,p,line1,line2) {
        this.k:=Min(this.w/v.w,(this.h-40)/536),this.ox:=(this.w-v.w*this.k)/2,this.oy:=0
        dc:=this.dc
        DllCall("PatBlt","ptr",dc,"int",0,"int",0,"int",this.w,"int",this.h,"uint",0x42)
        DllCall("StretchBlt","ptr",dc,"int",this.ox,"int",0,"int",v.w*this.k,"int",536*this.k,
            "ptr",src.dc,"int",0,"int",0,"int",v.w,"int",536,"uint",0xCC0020)
        DllCall("SelectObject","ptr",dc,"ptr",DllCall("GetStockObject","int",5,"ptr"))
        for a in v.rings
            this.circle(a,0xFFEE11)
        for a in v.hazards
            this.circle(a,0x2020FF)
        if p.target
            this.circle(p.target,0x00FF00)
        if v.ship {
            a:=v.ship
            this.circle(a,0x26BBFF)
            this.shape(0x00FF00,a.x,a.y,a.x+p.x*70,a.y+p.y*70,2)
        }
        if v.bar {
            b:=v.bar
            this.shape(0x30F5FF,b.x,b.y,b.r,b.b,1)
        }
        if v.button {
            a:=v.button
            this.shape(0xFF55ED,a.x-51*v.k/1000,a.y-18*v.k/1000,a.x+51*v.k/1000,a.y+18*v.k/1000,1)
        }
        DllCall("SetTextColor","ptr",dc,"uint",0xFFFFFF),DllCall("SetBkMode","ptr",dc,"int",1)
        DllCall("TextOutW","ptr",dc,"int",5,"int",284,"str",line1,"int",StrLen(line1))
        DllCall("TextOutW","ptr",dc,"int",5,"int",302,"str",line2,"int",StrLen(line2))
    }
    save() {
        DirCreate(Store.dir "\Snapshots")
        dest:=Store.dir "\Snapshots\Rocket-" A_Now ".png"
        cls:=Buffer(16)
        DllCall("ole32\CLSIDFromString","str","{557cf406-1a04-11d3-9a73-0000f81ef32e}","ptr",cls)
        DllCall("GdiFlush")
        if !DllCall("gdiplus\GdipCreateBitmapFromScan0","int",this.w,"int",this.h,"int",this.w*4,
            "int",0x22009,"ptr",this.ptr,"ptr*",&im:=0) {
            try DllCall("gdiplus\GdipSaveImageToFile","ptr",im,"str",dest,"ptr",cls,"ptr",0)
            finally DllCall("gdiplus\GdipDisposeImage","ptr",im)
        }
    }
}
