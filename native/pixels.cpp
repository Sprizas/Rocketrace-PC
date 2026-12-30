// Pixel primitives only. No window, input, filesystem or process access.
// Single caller. BGRA top-down frames remain owned by the AHK capture object.
#include <cstdint>
#include <cmath>
#include <algorithm>
#include <cstring>
#include <vector>
#ifdef _WIN32
#define API extern "C" __declspec(dllexport)
#else
#define API extern "C"
#endif
using namespace std;
using U = uint32_t;
using B = unsigned char;
static const U* rgb;
static int W,H;
static vector<B> gray;
static inline int R(U v){return (v>>16)&255;}
static inline int G(U v){return (v>>8)&255;}
static inline int L(U v){return v&255;}
static inline B intensity(U v){return (77*R(v)+150*G(v)+29*L(v))>>8;}
struct Image {int w,h; vector<B> v;};
static Image patterns[24];

API int Pattern(int i,const U* p,int w,int h){
    if(i<0||i>=24||!p||w<2||h<2||w>1024||h>512) return 0;
    Image& t=patterns[i];t.w=w;t.h=h;t.v.resize(w*h);
    for(int j=0;j<w*h;j++) t.v[j]=intensity(p[j]);
    return 1;
}
API unsigned Frame(const U* pixels,int w,int h){
    if(!pixels||w<640||w>4096||h!=536) return 0;
    W=w;H=h;rgb=pixels;gray.resize(w*h);
    unsigned hash=2166136261U;
    for(int i=0;i<w*h;i++){
        gray[i]=intensity(rgb[i]);
        if(!(i&7)) hash=(hash^(rgb[i]&0xffffff))*16777619U;
    }
    return hash|1u;
}
// Fraction in per mille. 0 returns mean brightness.
API int Area(int mode,int x,int y,int r,int b){
    int n=0,c=0;
    for(int j=max(y,0);j<min(H,b);j+=2)for(int i=max(x,0);i<min(W,r);i+=2){
        int pos=j*W+i;U v=rgb[pos];int red=R(v),g=G(v),blue=L(v);
        switch(mode){
        case 0:c+=gray[pos];break;
        case 1:c+=red>145&&g<85&&blue>25&&blue<185;break;
        case 2:c+=g>148&&red<211&&blue<152&&g>red+14;break;
        case 3:c+=red>=134&&g<110&&blue<=179;break;
        case 4:c+=gray[pos]>217;break;
        case 5:c+=red>122&&g<105&&blue<105;break;
        case 6:c+=red>180&&g>148&&blue<82;break;
        case 7:c+=gray[pos]<55;break;
        }
        n++;
    }
    return c*(mode?1000:1)/max(1,n);
}

// Stratified normalized correlation. Coarse search is followed by sub-grid
// refinement on a denser set of samples, with no full-sized template copies.
struct Grid {
    int offsets[640],values[640],n;
    double mean,var;
    void prepare(const Image& t,int w,int h,int nx,int ny){
        n=0;double sum=0,sq=0;
        for(int j=0;j<ny;j++) for(int i=0;i<nx;i++){
            double u=(i+0.25+((j*13+i*11)%19)/38.)/nx;
            double v=(j+0.25+((i*17+j*3)%23)/46.)/ny;
            int x=int(u*w),y=int(v*h);
            int k=t.v[min(t.h-1,int((y+.5)*t.h/h))*t.w+min(t.w-1,int((x+.5)*t.w/w))];
            offsets[n]=y*W+x;values[n]=k;n++;
            sum+=k;sq+=k*k;
        }
        mean=sum/n;var=sq-mean*sum;
    }
    double at(const B* p)const{
        int sum=0,sq=0,cross=0;
        for(int i=0;i<n;i++){
            int v=p[offsets[i]];sum+=v;sq+=v*v;cross+=values[i]*v;
        }
        double val=(sq-double(sum)*sum/n)*var;
        return val>1?(cross-mean*sum)/sqrt(val):0;
    }
};
API int Match(int id,int cx,int cy,int scale,int dx,int dy,int* xy){
    if(id<0||id>=24||!xy||patterns[id].v.empty())return 0;
    const auto& t=patterns[id];
    int w=(t.w*scale+500)/1000,h=(t.h*scale+500)/1000;
    int x0=max(0,cx-w/2-dx),x1=min(W-w,cx-w/2+dx);
    int y0=max(0,cy-h/2-dy),y1=min(H-h,cy-h/2+dy);
    if(w<3||h<3||x1<x0||y1<y0)return 0;
    Grid grid;grid.prepare(t,w,h,16,9);
    int step=(dx>=75?4:2),bx=x0,by=y0;
    double best=-1;
    for(int y=y0;y<=y1;y+=step)for(int x=x0;x<=x1;x+=step){
        double v=grid.at(gray.data()+W*y+x);
        if(v>best){best=v;bx=x;by=y;}
    }
    if(best<.31)return 0;
    grid.prepare(t,w,h,32,18);
    best=-1;
    for(int y=max(y0,by-step);y<=min(y1,by+step);y++)
    for(int x=max(x0,bx-step);x<=min(x1,bx+step);x++){
        double v=grid.at(gray.data()+W*y+x);
        if(v>best){best=v;xy[0]=x+w/2;xy[1]=y+h/2;}
    }
    return int(1000*best);
}

// Colors relative to luminance. The empty rail is violet-gray inside a black border.
static inline int material(U v){
    int r=R(v),g=G(v),b=L(v);
    if(g>145&&g>r+11&&b*2<g+15)return 1;
    if(r>175&&g>105&&r>g+5&&b*3<r*2)return 2;
    if(r>12&&g<83&&r<83&&b<105&&b>=g&&b>16&&abs(r-g)<26)return 3;
    return 0;
}
static inline bool ink(U v){return R(v)<30&&G(v)<30&&L(v)<38;}
// Returns fill, confidence, star bits and three individual gold ratios.
// Skip the three star outlines when following the bottom-connected fill.
static void measure(const U* p,int stride,int x,int top,int half,int h,int* o){
    constexpr double slots[]={.31,.56,.875};
    int gold[3]={},area[3]={},star=0,n=0,good=0,gaps=0,fill=0;
    int span=max(1,int(half*.62));
    for(int y=0;y<h;y++){
        double a=(y+.5)/h;
        int skip=-1;
        for(int i=0;i<3;i++)if(abs(a-slots[i])<.073)skip=i;
        int lime=0;
        for(int col=-span;col<=span;col++){
            int m=material(p[(top+h-y-1)*stride+x+col]);
            if(skip>=0){
                if(abs(a-slots[skip])<.046){area[skip]++;gold[skip]+=m==2;}
            }else{
                good+=m==1||m==3;n++;
                lime+=m==1;
            }
        }
        if(skip<0){
            if(lime*100<54*(2*span+1))gaps++;
            else if(gaps<=max(2,h/42))fill=int(1000*a);
        }
    }
    for(int i=0;i<3;i++){
        o[i+7]=gold[i]*1000/max(1,area[i]);
        if(o[i+7]>=250)star|=1<<i;
    }
    o[0]=fill;o[1]=good*1000/max(1,n);o[2]=star;
}
API void Strip(const U* p,int w,int h,int* o){
    if(w>=4&&h>=32)measure(p,w,w/2,0,w/2,h,o);
}
// Fit both borders across the right HUD, separately from any button match.
// For each scale, seek both rounded caps. Score the geometry and all unmasked
// rows before selecting a fit. The predicted height alone cannot authorize exit.
API int Shaft(int* out){
    double best=0;
    for(int s=600;s<=1380;s+=10){
        double k=s*.001;
        int a=H-int(382*k+.5),b=H-int(125*k+.5);
        int half=int(13*k+.5);
        for(int cx=W-int(53*k+.5)-8;cx<=W-int(53*k+.5)+8;cx++){
            if(cx+half+4>=W||a<2)continue;
            int sides=0,inside=0;
            for(int j=0;j<28;j++){
                const U* row=rgb+(a+(b-a)*(j+1)/29)*W+cx;
                for(int sign:{-1,1}){
                    int q=sign*half;
                    int low=min(intensity(row[q]),min(intensity(row[q-sign]),intensity(row[q+sign])));
                    sides+=ink(row[q])||ink(row[q-sign])||ink(row[q+sign])||
                        (low<105 && low+20<intensity(row[q-4*sign]));
                }
                inside+=material(row[0])>0;
            }
            if(sides<32||inside<18)continue;
            int top=a,bot=b;double ends=0;
            for(int edge:{-1,1}){
                int y=edge<0?a:b;
                double vote=-1;
                for(int d=-9;d<=9;d++){
                    int j=y+d;if(j<7||j>=H-7)continue;
                    const U* q=rgb+j*W+cx;
                    double val=0;
                    for(int i=-half/3;i<=half/3;i++){
                        val+=(ink(q[i]) || (intensity(q[i])<96 && intensity(q[i])+18<intensity(q[i-5*edge*W])))+.65*(material(q[i-5*edge*W])!=0)
                            +.35*(material(q[i+4*edge*W])==0);
                    }
                    val=val/(half/3*2+1)-.047*abs(d);
                    if(val>vote){vote=val;(edge<0?top:bot)=j;}
                }
                ends+=max(0.,vote);
            }
            double shape=.43*sides/56+.17*inside/28+.40*ends/4;
            if(shape<.55)continue;
            int z[10]={};
            measure(rgb,W,cx,top+2,half,bot-top-3,z);
            double merit=.67*shape+.33*z[1]*.001-.004*abs(cx-W+53*k);
            if(merit>best){
                best=merit;z[3]=cx-half;z[4]=top;z[5]=cx+half;z[6]=bot;
                z[1]=min(z[1],int(1000*(.52*shape+.48*z[1]*.001)));
                memcpy(out,z,sizeof z);
            }
        }
    }
    return int(best*1000);
}

// Connected regions and angular ring samples. Work in a cropped corridor.
struct Box {
    int l,r,t,b,n;
    int x()const{return (l+r)/2;}
    int y()const{return (t+b)/2;}
    int w()const{return r-l+1;}
    int h()const{return b-t+1;}
};
static vector<B> mask,seen;
static vector<int> fifo;
static int lw,lh,leftEdge,topEdge;
template<typename Fn> static void regions(int bit,int minpix,Fn fn){
    fill(seen.begin(),seen.end(),0);
    for(int p=0;p<lw*lh;p++){
        if(!(mask[p]&bit)||seen[p])continue;
        int n=1;seen[p]=1;fifo[0]=p;
        Box a{lw,0,lh,0,0};
        for(int i=0;i<n;i++){
            int u=fifo[i],x=u%lw,y=u/lw;
            a.l=min(a.l,x);a.r=max(a.r,x);a.t=min(a.t,y);a.b=max(a.b,y);
            for(int j=max(y-1,0);j<=min(y+1,lh-1);j++)
            for(int k=j*lw+max(0,x-1);k<=j*lw+min(x+1,lw-1);k++){
                if(!seen[k]&&(mask[k]&bit)){seen[k]=1;fifo[n++]=k;}
            }
        }
        a.n=n;
        if(n>=minpix)fn(a);
    }
}
struct Mark {int x,y,r,q,type;};
static double sq(double x){return x*x;}
static double dist(double x,double y){return sqrt(x*x+y*y);}
static Mark hoops[32];
static int countRing;
static int sensitivity;
static void checkRim(double x,double y,double rad){
    if(rad<5||rad>168||x<0||x>=lw||y<0||y>=lh)return;
    static double dx[32],dy[32];
    if(!dx[0])for(int j=0;j<32;j++){dx[j]=cos(j*3.14159265/16);dy[j]=sin(j*3.14159265/16);}
    int core=0,cover=0,votes[9]={},peak=2;
    constexpr double factors[]={.47,.65,.76,.84,.92,1,1.08,1.17,1.26};
    for(int i=0;i<32;i++){
        bool hit=false;
        for(int j=0;j<9;j++){
            int a=int(x+.5+rad*factors[j]*dx[i]),b=int(y+.5+rad*factors[j]*dy[i]);
            if(a>=0&&a<lw&&b>=0&&b<lh&&(mask[b*lw+a]&1)){
                if(j<2)core++;
                else {votes[j]++;hit=true;}
            }
        }
        cover+=hit;
    }
    for(int i=3;i<9;i++)if(votes[i]>votes[peak])peak=i;
    int quality=int((550*cover+450*votes[peak]-215*core)/32.);
    if(cover<18||core>33||quality<515-(sensitivity-100)*2.65)return;
    Mark z{leftEdge+int(x+.5),topEdge+int(y+.5),int(rad*factors[peak]+.5),quality,1};
    for(int i=0;i<countRing;i++){
        auto& m=hoops[i];
        if(dist(m.x-z.x,m.y-z.y)<max(6.,z.r*.47)&&m.r>.53*z.r&&m.r<1.78*z.r){
            if(m.q<z.q)m=z;
            return;
        }
    }
    if(countRing<32)hoops[countRing++]=z;
}
API int Objects(int ringSense,int k,Mark* out){
    leftEdge=max(0,W/2-370);topEdge=92;
    lw=min(W-83,W/2+370)-leftEdge;lh=345;
    int len=lw*lh;
    mask.resize(len);fifo.resize(len);seen.resize(len);
    int dark=0,night=0;
    for(int y=0;y<lh;y+=6)for(int x=0;x<lw;x+=6){
        U v=rgb[(topEdge+y)*W+x+leftEdge];
        dark+=L(v)<70&&G(v)<55&&R(v)<59;
        night+=L(v)>77&&G(v)<159&&R(v)<139;
    }
    int mode=dark*36>len*.19?4:(night*36>len*.28?3:2);
    bool tutor=Area(7,50,350,260,415)>80;
    for(int y=0;y<lh;y++)for(int x=0;x<lw;x++){
        int i=x+leftEdge,j=y+topEdge;
        U v=rgb[j*W+i];int r=R(v),g=G(v),b=L(v);
        B m=0;
        if(abs(i-W/2)<151&&j>143&&r>=72&&r<=200&&g>=33&&g<=148&&b<=93&&r>g+18&&g>b+10)m|=2;
        if(!(i>W-175*k/1000&&j>H-390*k/1000)&&!(tutor&&i<270&&j>238)){
            if(b>198&&g>174&&r>138&&r<b+17)m|=1;
            if(mode==2){if(b>=222&&g>=217&&r>=211)m|=4;}
            else if(mode==4){
                int hi=max(r,max(g,b)),lo=min(r,min(g,b));
                if(hi>=39&&hi<178&&lo>.745*hi)m|=4;
            }else if((r>=149&&g>=147&&b>=147)||(r>155&&g>164&&b<100)||(r>169&&g<106&&b<100))m|=4;
        }
        mask[y*lw+x]=m;
    }
    Mark ship{};
    regions(2,27,[&](Box a){
        if(a.w()<5||a.w()>65||a.h()<10||a.h()>88)return;
        int x=a.x()+leftEdge,y=a.t+topEdge,bright=0,purple=0,black=0;
        for(int j=y-40;j<y+3;j+=2)for(int i=x-24;i<=x+24;i+=2){
            U v=rgb[j*W+i];int r=R(v),g=G(v),b=L(v);
            bright+=b>165&&g>151&&r>146;
            purple+=b>89&&g<105&&r>=36&&r<=175;
            black+=r<65&&g<70&&b<71;
        }
        if(bright<17||(purple<10&&black<72))return;
        int q=min(420,purple*10)+min(250,bright*3)+min(230,black*2)+155-abs(x-W/2)*2;
        if(q>max(345,ship.q))ship={x,y-16,17,min(1000,q),0};
    });
    countRing=0;sensitivity=ringSense;
    regions(1,12,[&](Box z){
        int w=z.w(),h=z.h();
        if(max(w,h)<10||max(w,h)>340)return;
        if(w>.58*h&&w<1.6*h)checkRim(z.x(),z.y(),(w+h)*.25);
        // Algebraic circle fit for fragmented or partially occluded arcs.
        if(z.n<24||z.n>13000||min(w,h)<5)return;
        double xx=0,yy=0,xy=0,xd=0,yd=0,xm=0,ym=0;
        for(int i=0;i<z.n;i++){xm+=fifo[i]%lw;ym+=fifo[i]/lw;}
        xm/=z.n;ym/=z.n;
        for(int i=0;i<z.n;i++){
            double x=fifo[i]%lw-xm,y=fifo[i]/lw-ym,d=x*x+y*y;
            xx+=x*x;yy+=y*y;xy+=x*y;xd+=x*d;yd+=y*d;
        }
        double det=2*(xx*yy-xy*xy);
        if(det<1)return;
        double u=(xd*yy-yd*xy)/det,v=(yd*xx-xd*xy)/det;
        double rad=sqrt(u*u+v*v+(xx+yy)/z.n);
        if(rad<1.6*max(w,h))checkRim(xm+u,ym+v,rad);
    });
    int n=0;if(ship.q)out[n++]=ship;
    sort(hoops,hoops+countRing,[](Mark a,Mark b){return a.q*a.r>b.q*b.r;});
    for(int i=0;i<countRing&&n<16;i++){
        auto z=hoops[i];
        if(ship.q&&z.r<37&&abs(z.x-ship.x)<32&&z.y>ship.y-34&&z.y<ship.y+76)continue;
        out[n++]=z;
    }
    regions(4,100,[&](Box a){
        int w=a.w(),h=a.h(),x=a.x()+leftEdge,y=a.y()+topEdge;
        if(n==32||a.l==0||a.r==lw-1||w<18||w>245||h<9||h>205)return;
        double density=double(a.n)/(w*h);
        if(density<.36)return;
        if(ship.q&&dist(x-ship.x,y-ship.y)<max(34.,w*.65))return;
        for(int i=0;i<countRing;i++){
            auto z=hoops[i];
            if(dist(z.x-x,z.y-y)<z.r*.45&&w>z.r)return;
        }
        if(mode==3){
            if(w<1.65*h||w>6*h||Area(4,x-w/2,y-h/2,x+w/2,y+h/2)<55)return;
        }else if(w<.55*h||w>3.1*h||h<16)return;
        if(mode==2){
            if(!a.t||w<26||(w<h&&w<42)||(w>94&&density>.69&&w>.87*h&&w<1.18*h))return;
            int hot=0,edges=0;
            for(int i=0;i<a.n;i++){
                int pos=fifo[i];hot+=gray[(topEdge+pos/lw)*W+leftEdge+pos%lw]>=249;
                edges+=!(mask[pos-1]&4)||!(mask[pos+1]&4);
            }
            if((w>94&&hot>.49*w*h)||(w<1.1*h&&edges<=2*h&&density>.75))return;
        }
        out[n++]={x,y,(w+h)/4,int(density*1000),mode};
    });
    return n;
}
