class Session {
    __New(ui,dev,cfg,stats) {
        this.ui:=ui,this.log:=ui.log,this.dev:=dev,this.cfg:=cfg
        say:=ObjBindMethod(this.log,"event")
        this.ctrl:=Controls(dev,cfg,say),this.engine:=Engine(cfg,cfg.dry?Results():stats,say)
        this.gate:=Gate(),this.rect:=0,this.frame:=0,this.vision:=Vision(cfg.rings)
        this.active:=true,this.paused:=true,this.pauseReason:="Waiting for focused Roblox"
        this.next:=0,this.draw:=0,this.fps:=0,this.count:=0,this.lastHash:=0,this.generation:=0
        this.fpsTime:=Tick(),this.fresh:=this.fpsTime,this.activeAt:=0,this.saveAt:=0
        this.lastLevel:=0,this.lastShot:=-10000,this.avg:=0
        this.timer:=ObjBindMethod(this,"process"),this.watch:=ObjBindMethod(this,"guard")
    }
    start() {
        this.log.event(this.cfg.dry?"Detection only · no game input":"Live · waiting for verified HUD")
        SetTimer(this.watch,10,10)
        SetTimer(this.timer,5)
    }
    stop(reason) {
        Critical("On")
        this.active:=false,this.generation++,this.gate.stop()
        SetTimer(this.timer,0),SetTimer(this.watch,0)
        this.timer:=0,this.watch:=0
        try this.ctrl.cancel(reason,true)
        catch as e {
            this.log.event("Input release failed · " e.Message)
            try this.ctrl.cancel(reason,true)
        }
        this.engine.stop(reason)
        this.ui.status.Text:="STOPPED   /   " reason
        this.ui.running(false)
        if !this.cfg.dry
            try Store.save(this.engine.stats)
        try this.log.flush()
        Critical("Off")
    }
    pause(why) {
        if this.paused && this.pauseReason=why
            return
        this.generation++,this.ctrl.cancel(why)
        this.engine.suspend(Tick(),why)
        this.paused:=true,this.pauseReason:=why,this.activeAt:=0,this.lastHash:=0
        this.gate.interrupt(),this.rect:=0,this.vision:=Vision(this.cfg.rings)
        this.ui.status.Text:="RECOVERY   /   " why
    }
    guard(*) {
        if !this.active
            return
        Critical("On")
        try {
            if !this.dev.alive()
                return this.stop("Selected window closed")
            if !this.dev.focused()
                return this.pause("Focus lost")
            if this.rect && !Client.same(this.rect,this.dev.rect())
                return this.pause("Window geometry changed")
            this.ctrl.tick(Tick())
            if !this.paused && Tick()-this.fresh>240
                this.pause("Stale capture")
        } catch as e
            this.stop("Watchdog · " e.Message)
        finally Critical("Off")
    }
    process(*) {
        if !this.active || Tick()<this.next
            return
        try this.capture()
        catch as e {
            if this.active
                this.stop("Exception · " e.Message " · " e.Line)
        }
    }
    capture() {
        t:=Tick(), token:=this.generation
        this.next:=t+(this.paused?88:Max(1000/this.cfg.fps,Min(65,this.avg*1.12)))
        if !this.dev.focused()
            return this.pause("Focus lost")
        r:=this.dev.rect()
        if r.w<640 || r.h<360 || r.w/r.h<1.25 || r.w/r.h>7.6
            return this.pause("Unsupported client geometry")
        if this.rect && !Client.same(r,this.rect)
            return this.pause("Window geometry changed")
        this.rect:=r,w:=Round(r.w*536/r.h)
        if !this.frame || this.frame.w!=w
            this.frame:=Surface(w,536)
        try this.frame.grab(r)
        catch as e {
            this.ctrl.cancel("Capture failure")
            return this.stop("Capture failure · " e.Message)
        }
        captured:=Tick(), v:=this.vision.read(this.frame), now:=Tick()
        if !this.active || token!=this.generation
            return
        if !this.dev.valid(r)
            return this.pause(this.dev.focused()?"Window geometry changed":"Focus lost")
        this.avg:=.9*this.avg+.1*(now-t)
        if now-t>125 {
            this.ctrl.cancel("Stale frame")
            this.engine.meter.clear()
            return this.pause("Stale frame · " Round(now-t) " ms")
        }
        if this.lastHash=v.hash {
            if now-this.fresh>2000
                this.ui.status.Text:="RECOVERY   /   Waiting for fresh frames"
            return
        }
        this.lastHash:=v.hash,this.fresh:=now
        if this.paused {
            if !this.gate.ready(t,r,v.screen) {
                this.ui.status.Text:="RECOVERY   /   Checking " v.screen " · " r.w " × " r.h
                return
            }
            this.paused:=false,this.activeAt:=now,this.fpsTime:=now,this.count:=0
            this.log.event("Focused HUD verified · " v.screen " · " r.w "×" r.h)
        }
        e:=this.engine
        e.stats.runtime+=Max(0,now-this.activeAt),this.activeAt:=now
        p:=e.step(t,v,now-t)
        if e.state="STOPPED"
            return this.stop(e.reason)
        Critical("On")
        try {
            if !this.active || token!=this.generation
                return
            if !this.cfg.dry {
                if p.click && !this.ctrl.request
                    this.next:=Min(this.next,Tick()+10)
                this.ctrl.apply(e,p,v,r,t,Tick())
            }
        } finally Critical("Off")
        if !this.active || token!=this.generation
            return
        this.count++
        if now-this.fpsTime>=800
            this.fps:=Round(1000*this.count/(now-this.fpsTime),1),this.fpsTime:=now,this.count:=0
        if e.meter.level!=this.lastLevel {
            this.lastLevel:=e.meter.level
            if this.lastLevel
                this.log.event("Confirmed ×" this.lastLevel)
        }
        this.log.frame(t,v,p,this,captured-t,now-captured)
        if now>=this.draw {
            this.draw:=now+100
            confirmed:=(e.meter.level?"×" e.meter.level:"—") (e.meter.verified?"":" ?")
            this.ui.status.Text:=(this.cfg.dry?"PREVIEW   /   ":"") e.state "   ·   " this.fps " FPS   ·   " confirmed "   ·   " e.stats.success " ×12 cycles"
            shot:=this.cfg.shots && now-this.lastShot>10000 && (p.click || v.screen="Unknown" || (v.bar && !v.raw))
            if this.cfg.preview || shot {
                line1:=v.screen "   " e.state "   raw " (v.raw?"×" v.raw:"?") "   confirmed " confirmed "   fill " Round(v.fill/10) "%   quality " Round(v.conf/10) "%"
                line2:="HP " (v.hp<0?"?":v.hp) "   keys " (this.ctrl.keys()||this.ctrl.mouse?this.ctrl.keys() (this.ctrl.mouse?" LMB":""):"—")
                    . "   " this.fps " FPS   " Round(now-t) " ms   " p.reason
                this.ui.preview.render(this.frame,v,p,line1,line2)
                if this.cfg.preview
                    this.ui.picture.Value:="HBITMAP:*" this.ui.preview.handle
                if shot {
                    this.lastShot:=now
                    try this.ui.preview.save()
                }
            }
        }
        if now>this.saveAt {
            this.saveAt:=now+5000
            if !this.cfg.dry
                Store.save(e.stats)
        }
    }
}
