#Requires AutoHotkey v2.0 64-bit
#SingleInstance Ignore
;@Ahk2Exe-SetName Rocket Race PC
;@Ahk2Exe-SetVersion 2.0.0.0
;@Ahk2Exe-SetDescription Rocket Race PC - foreground visual controller
#Include src\Vision.ahk
#Include src\Pilot.ahk
#Include src\Engine.ahk
#Include src\Windows.ahk
#Include src\Diagnostics.ahk
#Include src\Session.ahk
#Include src\Dashboard.ahk

SetWorkingDir(A_ScriptDir)
DpiAware()
Thread("Interrupt",0)
global app:=0
global lk:=DllCall("CreateMutexW","ptr",0,"int",0,"str","Local\SprizasRocketRacePC","ptr")
if !lk || A_LastError=183
    ExitApp()
OnExit(Cleanup)
OnError(Failure)
try {
    Resources.start()
    app:=Dashboard()
    Hotkey("F9",(*)=>app.stop("F9 emergency stop"),"P20")
    Hotkey("F8",(*)=>app.start(true))
    if A_Args.Length && A_Args[1]="--self-test" {
        if !app.g.Hwnd || Resources.names.Count!=17
            throw Error("Dashboard or required patterns missing")
        if A_Args.Length>1 {
            obs:=Vision().read(Raster.Load(A_Args[2]))
            if obs.raw!=12 || !obs.button
                throw Error("Packaged vision check failed")
        }
        FileAppend("OK",A_ScriptDir "\self-test.ok")
        ExitApp(0)
    }
} catch as ex {
    Failure(ex)
}
Failure(ex,*) {
    if app
        try app.stop("Exception · " ex.Message)
    msg:=ex.Message " " ex.Extra " " ex.Stack
    if A_Args.Length
        FileAppend(msg,A_ScriptDir "\failure.log")
    else
        MsgBox(msg,"Rocket Race PC",16)
    ExitApp(1)
}
Cleanup(*) {
    if app
        app.close()
    Resources.close()
    if lk
        DllCall("CloseHandle","ptr",lk)
}
