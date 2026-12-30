#Requires AutoHotkey v2.0
#SingleInstance Off
#Include ..\src\Vision.ahk
#Include ..\src\Pilot.ahk
#Include ..\src\Engine.ahk
; BGRA frames on stdin. One original presentation timestamp per line.
SetWorkingDir(A_ScriptDir "\..")
OnExit((*)=>Resources.close())
try {
    Resources.start()
    engine1:=Engine(Settings(),Results(),(s)=>0), detector:=Vision()
    pixels:=Raster(Integer(A_Args[1]),536), source:=FileOpen("*","r")
    times:=FileRead(A_Args[2]), csv:=FileOpen(A_Args[3],"w","UTF-8-RAW")
    csv.WriteLine("frame,pts,screen,state,raw,level,fill,confidence,stars,hp,ship,rings,obstacles,target,keys,proposed,ms")
    count:=0, elapsed:=0, lastHash:=0, cmds:="", flights:=0, found:=0
    reference:=A_Args.Length>=4 && A_Args[4]="--reference"
    firstMax:=[0,0],rewards:=[false,false],walk:=false
        for row in StrSplit(times,Chr(10),Chr(13)) {
            if !IsNumber(row)
                continue
            t:=row*1000, done:=0
            while done<pixels.data.Size {
                n:=source.RawRead(pixels.ptr+done,pixels.data.Size-done)
                if !n
                    throw Error("Truncated input at " count)
                done+=n
            }
            startTime:=Tick(), obs:=detector.read(pixels)
            if obs.hash=lastHash
                dec:=Decision()
            else
                dec:=engine1.step(t,obs,Tick()-startTime)
            lastHash:=obs.hash, ms:=Tick()-startTime,elapsed+=ms
            if reference {
                raceNo:=t<68400?1:2
                if obs.raw=12 && !firstMax[raceNo]
                    firstMax[raceNo]:=t
                if obs.screen="Rewards"
                    rewards[raceNo]:=true
                if dec.keys="S" && obs.screen="Entrance"
                    walk:=true
                if dec.keys && (obs.screen!="Flight" && obs.screen!="Entrance"
                    || (t>9800 && t<13160) || (t>76000 && t<79460) || (t>57500 && t<68400))
                    throw Error("Input before launch or during rewards at " row)
                if dec.click="END_RACE" && (obs.raw!=12 || t-firstMax[raceNo]<44.99 || t-firstMax[raceNo]>250)
                    throw Error("Invalid End timing at " row)
            }
            if dec.click {
                FileAppend(Format("{:.3f} {} ({},{})",row,dec.click,obs.button.x,obs.button.y) Chr(10),"*")
                cmds.=dec.click " "
                engine1.dispatched(dec.click,t)
            }
            if obs.screen="Flight"
                flights++,found+=!!obs.ship
            csv.WriteLine(Format("{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{:.3f}",count,row,obs.screen,engine1.state,
                obs.raw,engine1.meter.level,obs.fill,obs.conf,obs.stars,obs.hp,!!obs.ship,obs.rings.Length,obs.hazards.Length,
                dec.target?dec.target.x ":" dec.target.y:"",dec.keys,dec.click,ms))
            count++
        }
    csv.Close()
    FileAppend(Format("{} frames. {} flight, {} player. {:.1f} processing FPS excluding decoding and file I/O.",count,flights,found,count*1000/elapsed) Chr(10),"*")
    if reference {
        if !walk || !rewards[1] || !rewards[2] || firstMax[1]<53250 || firstMax[2]<122080
            throw Error("Missing re-entry evidence or premature milestone")
        if count!=3855 || Trim(cmds)!="START_RACE END_RACE CONFIRM_EXIT START_RACE END_RACE CONFIRM_EXIT" || engine1.stats.success!=1
            throw Error("Unexpected reference replay sequence")
    }
} catch as ex {
    FileAppend(ex.Message " " ex.Extra " " ex.Stack,"**")
    ExitApp(1)
}
ExitApp(0)
