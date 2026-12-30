class Dashboard {
    __New() {
        this.cfg:=Store.load(Settings),this.stats:=Store.load(Results),this.log:=Diagnostics()
        this.session:=0,this.manual:=false,this.clients:=[],this.preview:=Preview()
        g:=Gui(,"Rocket Race PC   /   V2.0"), this.g:=g
        g.BackColor:="111720",g.SetFont("s10 cE8F0F6","Segoe UI")
        g.OnEvent("Close",(*)=>ExitApp())
        g.AddText("x22 y14 w333 h36 c4FE1D0","ROCKET RACE    /    PC   2.0").SetFont("s15 bold")
        this.startBtn:=g.AddButton("x452 y11 w118 h35","Start   F8")
        this.startBtn.OnEvent("Click",(*)=>this.start(false))
        this.stopBtn:=g.AddButton("x580 y11 w118 h35","Stop   F9")
        this.stopBtn.OnEvent("Click",(*)=>this.stop())
        this.status:=g.AddText("x24 y53 w680 h25 c8BDDF8","IDLE   /   Choose a Roblox client")
        this.tabs:=g.AddTab3("x20 y82 w680 h531 Background17202D",["  Flight  ","  Settings  ","  Statistics  "])
        this.tabs.UseTab(1)
        this.windows:=g.AddDropDownList("x42 y123 w503 r6 Background233042",[])
        this.refreshBtn:=g.AddButton("x555 y121 w120 h28","Refresh")
        this.refreshBtn.OnEvent("Click",(*)=>this.refresh())
        this.checks:=Map()
        this.addCheck("dry","Detection only",42,161,170)
        this.addCheck("restart","Automatic restart",239,161,190)
        this.addCheck("preview","Debug preview",462,161,180)
        this.picture:=g.AddPicture("x42 y191 w636 h322 Background0A1019")
        this.events:=g.AddEdit("x42 y522 w636 h75 ReadOnly -Wrap Background0A1019 cB4C7DD")
        this.events.SetFont("s9","Consolas")
        this.tabs.UseTab(2)
        this.edits:=Map()
        items:=["fps|FPS limit","steering|Steering %","rings|Ring sensitivity %","avoidance|Avoidance %",
            "walk|Backwards hold (ms)","pause|Retry pause (ms)","tries|Maximum approaches","latency|Input latency (ms)",
            "hold|Click hold (ms)","up|Fly up","left|Fly left","down|Fly down","right|Fly right","back|Walk backwards"]
        for i,item in items {
            field:=StrSplit(item,"|"),name:=field[1]
            x:=i<=9?43:375,y:=136+Mod(i-1,9)*40
            g.AddText("x" x " y" y " w200 h24",field[2])
            this.edits[name]:=g.AddEdit("x" (x+205) " y" (y-3) " w88 h26 Background233042",this.cfg.%name%)
        }
        this.addCheck("shots","Local diagnostic snapshots",375,347,274)
        g.AddText("x375 y387 w280 h106 c9AAFC6","Flight keys must be distinct. Use letters, digits or arrow names. The backwards key can also be Fly down. Click duration is 50–100 ms.")
        g.AddText("x44 y516 w451 h68 c9AAFC6","Settings apply on the next start. Focus and resize interruptions recover automatically. After a manual stop use F8.")
        this.saveBtn:=g.AddButton("x540 y525 w125 h33","Save settings")
        this.saveBtn.OnEvent("Click",(*)=>this.save())
        this.tabs.UseTab(3)
        this.statRows:=[]
        for i,item in this.stats.report() {
            y:=134+(i-1)*38
            g.AddText("x48 y" y " w340 h27 cAFC6DF",StrSplit(item,"|")[1])
            val:=g.AddText("x429 y" y " w227 h27 Right c54E1CB","")
            val.SetFont("s11 bold")
            this.statRows.Push(val)
        }
        this.resetBtn:=g.AddButton("x480 y527 w175 h36","Reset statistics")
        this.resetBtn.OnEvent("Click",(*)=>this.reset())
        this.tabs.UseTab()
        this.footer:=g.AddText("x22 y635 w460 h25 c97ABB9","Foreground only   ·   One window   ·   F9 releases input")
        g.AddButton("x507 y623 w193 h35","Export diagnostics").OnEvent("Click",(*)=>this.export())
        try DllCall("dwmapi\DwmSetWindowAttribute","ptr",g.Hwnd,"int",20,"int*", &dark:=1,"int",4)
        for ctrl in g
            if ctrl.Type="Button" || ctrl.Type="Edit" || ctrl.Type="DropDownList"
                try DllCall("uxtheme\SetWindowTheme","ptr",ctrl.Hwnd,"str","DarkMode_Explorer","ptr",0)
        this.checks["preview"].OnEvent("Click",(*)=>this.previewChanged())
        this.refresh()
        this.log.event("F8 starts · F9 stops · detection only sends no input")
        this.running(false)
        this.panel()
        this.panelTimer:=ObjBindMethod(this,"panel")
        SetTimer(this.panelTimer,500)
        g.Show("w720 h670")
    }
    addCheck(name,title,x,y,w) {
        box:=this.g.AddCheckbox("x" x " y" y " w" w " h23",title)
        box.Value:=this.cfg.%name%,this.checks[name]:=box
    }
    previewChanged() {
        this.cfg.preview:=this.checks["preview"].Value
        if !this.cfg.preview
            this.picture.Value:=""
    }
    running(on) {
        for ctrl in [this.startBtn,this.refreshBtn,this.windows,this.saveBtn,this.resetBtn]
            ctrl.Enabled:=!on
        for name,ctrl in this.edits
            ctrl.Enabled:=!on
        for name,ctrl in this.checks
            ctrl.Enabled:=!on || name="preview"
        this.stopBtn.Enabled:=on
        if this.manual
            this.startBtn.Enabled:=false
    }
    panel(*) {
        if this.log.dirty {
            this.events.Value:=this.log.text,this.log.dirty:=false
            SendMessage(0x115,7,0,this.events)
        }
        try this.log.flush()
        for i,item in this.stats.report()
            this.statRows[i].Text:=StrSplit(item,"|")[2]
    }
    refresh() {
        this.clients:=Client.list()
        list:=[]
        for c in this.clients
            list.Push(WinGetTitle(c.id) "   /   PID " c.pid)
        this.windows.Delete()
        this.windows.Add(list.Length?list:["Open Roblox, then click Refresh"])
        this.windows.Choose(1)
    }
    save() {
        try {
            c:=Settings()
            for name,ctrl in this.edits
                c.%name%:=ctrl.Value
            for name,ctrl in this.checks
                c.%name%:=ctrl.Value
            this.cfg:=c.validate()
            Store.save(c)
            this.status.Text:="Settings saved"
            return true
        } catch as e {
            this.status.Text:=e.Message
            return false
        }
    }
    start(hotkey:=true) {
        if (this.session && this.session.active) || (this.manual && !hotkey)
            return
        if !this.clients.Length
            this.refresh()
        i:=this.windows.Value
        if !i || i>this.clients.Length || !this.clients[i].alive() {
            this.status.Text:="Refresh and choose an open Roblox window."
            return
        }
        if !this.save()
            return
        dev:=this.clients[i]
        this.manual:=false
        this.session:=Session(this,dev,this.cfg,this.stats)
        this.running(true)
        this.session.start()
        if !this.cfg.dry && !hotkey
            try WinActivate(dev.id)
    }
    stop(reason:="Manual stop") {
        this.manual:=true
        if this.session && this.session.active
            this.session.stop(reason)
        this.running(false)
        this.footer.Text:="Stopped manually   ·   Press F8 to restart"
    }
    reset() {
        this.stats:=Results()
        Store.save(this.stats)
        this.panel()
    }
    export() {
        try this.log.export()
        catch as e
            this.log.event(e.Message)
    }
    close(*) {
        if this.session && this.session.active
            this.session.stop("Application closed")
        try this.log.flush()
    }
}
