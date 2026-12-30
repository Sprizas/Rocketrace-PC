Bound(v, a, b) => Max(a, Min(v,b))
Len2(x,y) => Sqrt(x*x+y*y)
class Track {
    __New(z,t) {
        this.z:=z, this.time:=t, this.vx:=0, this.vy:=0, this.growth:=0, this.hits:=1
    }
    update(z,t) {
        dt:=Max(.008,(t-this.time)/1000), a:=1-Exp(-dt/.097)
        this.vx+=a*(Bound((z.x-this.z.x)/dt,-620,620)-this.vx)
        this.vy+=a*(Bound((z.y-this.z.y)/dt,-620,620)-this.vy)
        this.growth+=a*(Bound((z.r-this.z.r)/dt,-360,360)-this.growth)
        this.time:=t, this.z:=z, this.hits++
    }
    static associate(old,items,t) {
        result:=[]
        for z in items {
            index:=0, minError:=1e6
            for i,tr in old {
                dt:=(t-tr.time)/1000
                if dt>.19 || tr.z.kind!=z.kind || z.r<tr.z.r*.41 || z.r>tr.z.r*2.5
                    continue
                err:=Len2(tr.z.x+dt*tr.vx-z.x,tr.z.y+dt*tr.vy-z.y)+1.4*Abs(tr.z.r+dt*tr.growth-z.r)
                if err<minError && err<16+.52*z.r+Min(43,dt*260)
                    index:=i, minError:=err
            }
            if index {
                tr:=old.RemoveAt(index)
                tr.update(z,t)
            } else
                tr:=Track(z,t)
            result.Push(tr)
        }
        for tr in old
            if t-tr.time<190
                result.Push(tr)
        return result
    }
}

class Pilot {
    __New(cfg) {
        this.cfg:=cfg, this.ship:=0, this.lock:=0, this.rings:=[], this.hazards:=[]
        this.hp:=3, this.caution:=-1, this.last:=-1
        this.gain:=[188,188], this.latency:=cfg.latency, this.axes:=[0,0]
        this.flipped:=[-500,-500], this.error:=[0,0], this.held:=[0,0]
        this.onset:=[0,0], this.before:=[0,0], this.seenResponse:=[false,false]
    }
    ; Only acknowledged key transitions can train the steering model.
    dispatched(x,y,t) {
        for i,d in [x,y] {
            if this.held[i]=d
                continue
            this.onset[i]:=t, this.held[i]:=d, this.seenResponse[i]:=false
            this.before[i]:=this.ship ? (i=1?this.ship.z.x:this.ship.z.y) : 0
        }
    }
    learn(t) {
        for i,d in this.held {
            age:=t-this.onset[i]
            if !d || age<20 || age>500 || this.ship.z.q<.6 || !this.before[i]
                continue
            delta:=((i=1?this.ship.z.x:this.ship.z.y)-this.before[i])*d
            if delta<4
                continue
            if !this.seenResponse[i] && age<245 {
                this.latency:=.91*this.latency+.09*Bound(age-15,15,215)
                this.seenResponse[i]:=true
            }
            if age>this.latency+55
                this.gain[i]:=.92*this.gain[i]+.08*Bound(delta*1000/(age-this.latency),90,360)
        }
    }
    offset(tr,lead,px,py,t) {
        dt:=Min(.24,lead+(t-tr.time)/1000), r:=Max(0,tr.z.r+tr.growth*dt)
        ; Account for the vanishing point. Only a near hoop should be
        ; centered directly over the hull.
        depth:=Min(1,r/115), yAim:=py*depth+(py*.38+108)*(1-depth)
        return {x:tr.z.x+tr.vx*dt-px,y:tr.z.y+tr.vy*dt-yAim,r:r}
    }
    step(t,v,lag,p) {
        dt:=this.last<0?.033:Bound((t-this.last)/1000,.005,.16), this.last:=t
        horizon:=Min(.21,(lag+this.latency)/1000+.55*dt)
        if v.hp>=0 {
            if v.hp<this.hp
                this.caution:=t+850
            this.hp:=v.hp
        }
        if v.ship {
            if !this.ship || t-this.ship.time>220
                this.ship:=Track(v.ship,t)
            else {
                this.ship.update(v.ship,t)
                this.learn(t)
            }
        }
        this.rings:=Track.associate(this.rings,v.rings,t)
        this.hazards:=Track.associate(this.hazards,v.hazards,t)
        if !this.ship || t-this.ship.time>155 || !this.hp {
            this.axes:=[0,0], this.error:=[0,0], this.lock:=0
            p.reason:="Reacquiring rocket"
            return p
        }
        lead:=horizon*.55+(t-this.ship.time)/1000
        px:=this.ship.z.x+this.ship.vx*lead, py:=this.ship.z.y+this.ship.vy*lead
        risk:=this.cfg.avoidance/100*(1+.19*(3-this.hp)+.25*(t<this.caution))
        danger:=[]
        for tr in this.hazards {
            if !risk || (tr.hits<2 && tr.z.r<36) || tr.growth< -60
                continue
            a:=this.offset(tr,horizon+.07,px,py,t)
            a.r:=(a.r+21+Max(0,tr.growth)*.05)*risk
            danger.Push(a)
        }
        best:=.25, choice:=0, dx:=(v.w*.5-px)*.58, dy:=(332-py)*.58
        for tr in this.rings {
            z:=tr.z, age:=(t-tr.time)/1000
            if z.r>125 || tr.growth< -75 || age>.12 || (age>.08 && tr!=this.lock)
                continue
            pos:=this.offset(tr,horizon,px,py,t)
            eta:=Bound((118-pos.r)/Max(48,tr.growth*1.6),.03,1.6)
            reachX:=42+eta*this.gain[1], reachY:=42+eta*this.gain[2]
            miss:=Max(0,Len2(pos.x,pos.y)-pos.r*.64)
            cost:=Len2(pos.x/reachX,pos.y/reachY)*miss/Max(1,Len2(pos.x,pos.y))
            if cost>1 || (pos.r>97 && miss>50)
                continue
            blocked:=0
            for a in danger {
                f:=Bound((pos.x*a.x+pos.y*a.y)/Max(1,pos.x**2+pos.y**2),0,1)
                blocked+=Max(0,1-Len2(a.x-pos.x*f,a.y-pos.y*f)/a.r)
            }
            value:=1.5*z.q+Min(1.45,z.r/38)+.4*Min(1,tr.hits/4)+.48*(tr=this.lock)
                -2.7*cost-2.6*blocked-7*age
            if value>best
                best:=value, choice:=tr, dx:=pos.x, dy:=pos.y
        }
        this.lock:=choice, p.target:=choice?choice.z:0
        evade:=false, maxRisk:=0
        for a in danger {
            score:=1-Len2(a.x-dx*.4,a.y-dy*.4)/(1.38*a.r)
            if score<=maxRisk || Len2(a.x,a.y)>1.55*a.r
                continue
            maxRisk:=score, evade:=a
        }
        if evade {
            if Abs(evade.x)>Abs(evade.y)*1.3
                dx:=Max(58,evade.r)*(evade.x>0?-1:1)
            else
                dy:=Max(58,evade.r)*(evade.y>=0?-1:1)
        }
        p.reason:=evade?"Avoid hazard":(choice?"Tracking ring":"Recenter")
        for i,delta in [dx,dy] {
            this.error[i]+=(evade?1:1-Exp(-dt/.043))*(delta-this.error[i])
            dead:=(9+(choice?.15*choice.z.r:4))*100/this.cfg.steering
            if !evade && this.axes[i]*this.error[i]>0
                dead*=.58
            d:=Abs(this.error[i])<dead?0:(this.error[i]>0?1:-1)
            if !evade && this.axes[i]*d<0 && t-this.flipped[i]<85
                d:=0
            if d!=this.axes[i] && d
                this.flipped[i]:=t
            this.axes[i]:=d
        }
        p.x:=this.axes[1],p.y:=this.axes[2]
        if p.x
            p.keys:=p.x>0?this.cfg.right:this.cfg.left
        if p.y
            p.keys:=Trim(p.keys " " (p.y>0?this.cfg.down:this.cfg.up))
        return p
    }
}
