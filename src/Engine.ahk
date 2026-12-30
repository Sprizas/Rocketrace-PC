class Settings {
    static bounds:=Map("fps",[20,60],"steering",[40,180],"rings",[50,150],"avoidance",[0,200],
        "walk",[100,3000],"pause",[200,3000],"tries",[1,6],"latency",[0,250],"hold",[50,100],
        "restart",[0,1],"dry",[0,1],"preview",[0,1],"shots",[0,1])
    __New() {
        this.up:="W",this.left:="A",this.down:="S",this.right:="D",this.back:="S"
        this.fps:=45,this.steering:=100,this.rings:=100,this.avoidance:=100
        this.walk:=850,this.pause:=650,this.tries:=3,this.latency:=65,this.hold:=75
        this.restart:=1,this.dry:=0,this.preview:=1,this.shots:=0
    }
    validate() {
        for name,limits in Settings.bounds {
            n:=this.%name%
            if !IsInteger(n) || n<limits[1] || n>limits[2]
                throw Error("Check " name " (" limits[1] "–" limits[2] ")")
            this.%name%:=Integer(n)
        }
        used:=Map()
        for name in ["up","left","down","right","back"] {
            k:=StrUpper(Trim(this.%name%))
            if !RegExMatch(k,"^([A-Z0-9]|LEFT|UP|DOWN|RIGHT)$") || (name!="back" && used.Has(k))
                throw Error("Use distinct flight keys. Choose letters, digits or arrow names.")
            used[k]:=true, this.%name%:=k
        }
        return this
    }
}
class Results {
    __New() {
        this.completed:=0,this.success:=0,this.runtime:=0,this.toMax:=0
        this.cycleSum:=0,this.fastest:=0,this.recoveries:=0
    }
    validate() {
        for name,n in this.OwnProps() {
            if !IsNumber(n) || n<0
                throw Error("Invalid statistics")
            this.%name%:=Number(n)
        }
        if this.completed<this.success
            throw Error("Invalid race count")
        return this
    }
    record(ms,reach) {
        this.completed++, this.cycleSum+=ms
        if reach>=0 {
            this.success++, this.toMax+=reach
            if !this.fastest || ms<this.fastest
                this.fastest:=ms
        }
    }
    hourly => this.runtime?3600000*this.success/this.runtime:0
    report() {
        a:=this.completed, s:=this.success, t:=Floor(this.runtime/1000)
        return ["Completed races|" a,"Successful ×12 cycles|" s,"Failed races|" (a-s),
            "Success rate|" (a?Round(100*s/a,1) "%":"—"),"×12 cycles per hour|" Round(this.hourly,2),
            "Average time to ×12|" (s?Round(this.toMax/s/1000,2) " s":"—"),
            "Average cycle|" (a?Round(this.cycleSum/a/1000,2) " s":"—"),
            "Fastest successful cycle|" (s?Round(this.fastest/1000,2) " s":"—"),
            "Active runtime|" Format("{:02}:{:02}:{:02}",t//3600,Mod(t//60,60),Mod(t,60)),
            "Recovery attempts|" this.recoveries]
    }
}
class Store {
    static dir:=EnvGet("LOCALAPPDATA") "\RocketRacePC\V2"
    static load(cls) {
        obj:=cls(), f:=this.dir "\" cls.Prototype.__Class ".ini"
        if FileExist(f) {
            for name,v in obj.OwnProps()
                obj.%name%:=IniRead(f,"V2",name,v)
            try return obj.validate()
            catch
                return cls()
        }
        return obj
    }
    static save(obj) {
        DirCreate(this.dir)
        f:=this.dir "\" obj.__Class ".ini", data:=""
        for name,v in obj.OwnProps()
            data.=name "=" v Chr(10)
        IniWrite(Trim(data,Chr(10)),f ".tmp","V2")
        FileMove(f ".tmp",f,1)
    }
}

class Multiplier {
    __New() {
        this.level:=0
        this.clear()
    }
    clear() {
        this.first:=-1, this.previous:=-1, this.candidate:=0, this.verified:=false
    }
    update(v,t) {
        this.verified:=false
        if v.screen!="Flight" || !v.raw || v.conf<840 || v.raw<this.level
            || (v.raw=12 && (v.stars!=7 || v.fill<770)) {
            this.clear()
            return false
        }
        if this.candidate!=v.raw || t-this.previous>220 || t<=this.previous {
            this.first:=t, this.candidate:=v.raw
        }
        this.previous:=t
        if t-this.first>=45 {
            this.level:=v.raw,this.verified:=true
            return this.level=12
        }
        return false
    }
}
class Decision {
    __New() {
        this.keys:="",this.x:=0,this.y:=0,this.click:="",this.park:=false
        this.target:=0,this.reason:="",this.deadline:=1e15
    }
}
class Engine {
    __New(cfg,stats,logger) {
        this.cfg:=cfg, this.stats:=stats, this.log:=logger, this.state:="IDLE"
        this.last:=-1, this.lastScreen:="", this.reason:="",this.race:=0
        this.reset(0)
    }
    reset(t) {
        this.race++,this.cycle:=t,this.start:=-1,this.maxAt:=-1
        this.pilot:=Pilot(this.cfg),this.meter:=Multiplier()
        this.entered:=false,this.finish:=false,this.reward:=false,this.owned:=false
        this.pending:="",this.kind:="",this.attempt:=0,this.at:=-1,this.retryAt:=0
        this.used:=0,this.walkUntil:=0,this.nextWalk:=0,this.btn:=0,this.parked:=false
        this.reacquired:=false,this.flightSince:=-1,this.retries:=0
    }
    transition(name) {
        if this.state!=name {
            this.state:=name
            this.log.Call(name)
        }
    }
    stop(reason) {
        this.reason:=reason
        this.transition("STOPPED")
        this.log.Call(reason)
        return Decision()
    }
    suspend(t,why) {
        if this.state="STOPPED"
            return
        this.stats.recoveries++,this.pilot:=Pilot(this.cfg),this.meter:=Multiplier()
        this.reacquired:=true
        this.btn:=0,this.walkUntil:=0,this.nextWalk:=t+this.cfg.pause
        this.lastScreen:="",this.pending:="",this.retryAt:=t+500
        this.transition("RECOVERY")
        this.log.Call(why)
    }
    ; Called only after SendInput accepted mouse-down, or by the replay simulator.
    dispatched(kind,t) {
        this.pending:=kind,this.at:=t,this.attempt++
        if kind="START_RACE" && this.start<0
            this.start:=t
        if kind="END_RACE"
            this.owned:=true
    }
    feedback(s,t) {
        a:=this.pending
        if !a
            return
        if ((a="START_RACE" && InStr("|Loading|Countdown|Flight|","|" s "|"))
            || (a="END_RACE" && s="Dialog")
            || (a!="START_RACE" && InStr("|Score|Return|Rewards|Entrance|","|" s "|"))) {
            this.log.Call("Button response confirmed · " a)
            this.pending:=""
        } else if t-this.at>=(a="END_RACE"?2600:1600) {
            this.log.Call("Button response timeout · " a " · " this.attempt)
            this.pending:=""
        }
    }
    request(p,kind,t,v) {
        if this.pending || !v.button || t<this.retryAt
            return p
        if this.kind!=kind
            this.kind:=kind,this.attempt:=0,this.retries:=0
        if this.attempt>=3 {
            if this.retries>=1
                return this.stop(kind " did not respond after bounded recovery")
            this.retries++,this.stats.recoveries++,this.retryAt:=t+2400,this.attempt:=0
            this.btn:=0,this.parked:=false,this.transition("RECOVERY")
            this.log.Call("Rechecking unchanged button after three attempts")
            return p
        }
        this.transition(kind)
        p.click:=kind
        return p
    }
    step(t,v,lag:=0) {
        p:=Decision(), s:=v.screen
        if this.state="STOPPED" || t<=this.last
            return p
        if this.last<0 {
            this.cycle:=t
            this.transition("FIND_ENTRANCE")
        }
        if this.lastScreen!=s {
            this.since:=t,this.btn:=0,this.lastScreen:=s
        }
        if this.last<0 || t-this.last>220 || this.since=t
            this.stable:=t
        this.last:=t,seen:=t-this.since,steady:=t-this.stable
        this.feedback(s,t)
        if s!="Entrance" && this.walkUntil
            this.walkUntil:=0,this.nextWalk:=t+this.cfg.pause
        if s!="Flight"
            this.meter.clear()
        if s="Unknown" {
            if seen>60000
                return this.stop("Unknown HUD for 60 s")
            if seen>10000 && this.state!="RECOVERY" {
                this.stats.recoveries++
                this.transition("RECOVERY")
            }
            return p
        }
        if s="Dialog" {
            if seen>20000
                return this.stop("Exit dialog timeout")
            if this.owned && !this.finish && steady>=45
                return this.request(p,"CONFIRM_EXIT",t,v)
            return p
        }
        if s="Score" || s="Return" || s="Rewards" {
            this.finish:=true,this.owned:=false
            if s="Rewards" && steady>=40
                this.reward:=true
            this.transition(s="Return"?"RETURN_TO_LOBBY":"RECEIVE_REWARDS")
            if seen>75000
                return this.stop("Reward return timeout")
            return p
        }
        if s="Menu" || s="Entrance" {
            if this.finish || this.entered {
                this.transition("RETURN_TO_LOBBY")
                ; The recording contains a lobby flash BEFORE the reveal.
                if steady<(this.reward?70:3500) || (s="Menu" && !v.button)
                    return p
                if this.entered
                    this.stats.record(t-this.cycle,this.maxAt>=0?this.maxAt-this.start:-1)
                this.transition("RESTART")
                this.reset(t)
                if !this.cfg.restart
                    return this.stop("Automatic restart disabled")
            }
            if s="Menu" {
                if seen>30000
                    return this.stop("Menu did not clear")
                if !v.button {
                    this.btn:=0
                    if v.park && !this.parked && steady>=140
                        p.park:=true
                    return p
                }
                prev:=this.btn,this.btn:=v.button
                if !prev || steady<110 || Len2(prev.x-v.button.x,prev.y-v.button.y)>4
                    return p
                return this.request(p,"START_RACE",t,v)
            }
            if this.start>=0 && t-this.start<7000
                return p
            if this.walkUntil && t>=this.walkUntil
                this.walkUntil:=0,this.nextWalk:=t+this.cfg.pause
            if steady<65 || t<this.nextWalk {
                this.transition("FIND_RACE_MENU")
                return p
            }
            if !this.walkUntil {
                if this.used>=this.cfg.tries
                    return this.stop("Entrance approach limit reached")
                if this.used
                    this.stats.recoveries++
                this.used++,this.walkUntil:=t+this.cfg.walk
            }
            this.transition("WALK_BACKWARDS")
            p.keys:=this.cfg.back,p.deadline:=this.walkUntil
            return p
        }
        if s="Loading" || s="Countdown" {
            if this.finish || (this.entered && this.flightSince>=0 && steady>180)
                this.reset(t)
            if s="Loading" {
                this.transition("LOADING")
                if seen>75000
                    return this.stop("Loading exceeded 75 s")
            } else {
                this.transition("COUNTDOWN")
                if seen>30000
                    return this.stop("Countdown exceeded 30 s")
            }
            return p
        }
        if s="Flight" && !this.finish {
            ; After a discontinuity there is no evidence this flight still
            ; belongs to the old race. Require a new meter confirmation.
            if this.reacquired {
                this.maxAt:=-1,this.owned:=false,this.reacquired:=false
                this.flightSince:=t
            }
            if !this.entered {
                this.entered:=true,this.flightSince:=t,this.meter:=Multiplier()
                if this.start<0
                    this.start:=t
            }
            if t-this.flightSince>300000
                return this.stop("Flight HUD unchanged for five minutes")
            if this.state="CONFIRM_EXIT" && t-this.at<2500
                return p
            if this.maxAt<0
                this.transition("FLYING")
            if this.meter.update(v,t) {
                if this.maxAt<0 {
                    this.maxAt:=t
                    this.transition("MAX_MULTIPLIER_REACHED")
                }
                if v.button
                    return this.request(p,"END_RACE",t,v)
            }
            if this.maxAt<0 || !v.button
                return this.pilot.step(t,v,lag,p)
        }
        return p
    }
}
