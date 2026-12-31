typedef unsigned char byte;
typedef unsigned short word;
typedef unsigned int uint;
typedef struct {short a,b,c,d; int x,y;} Matrix;
static int pos(int i,int h){return (2*i+1)*20480/h-128;}
static const int dims[3][8]={{8,8,16,16,32,32,64,64},{16,8,32,8,32,16,64,32},{8,16,8,32,16,32,32,64}};

static byte flat2[2][512*512];
/* Face de bloc recalculee en sous-pixel (coordonnees natives GBA). l/r : bord gauche/droit partage
   avec une face voisine (regle de remplissage unique, pas de lissage, donc pas de couture). */
typedef struct {int on; float x0,y0,x1,y1,h; int l,r;} Quad;
static inline float clamp01(float v){return v<0?0:v>1?1:v;}
static inline uint mix(uint d,uint s,int a){ /* a sur 256 */
 uint rb=((d&0xff00ff)*(256-a)+(s&0xff00ff)*a)>>8, g=((d&0x00ff00)*(256-a)+(s&0x00ff00)*a)>>8;
 return (rb&0xff00ff)|(g&0x00ff00);
}
static void quad(uint *out,int W,int H,int scale,const Quad *q,int w,int h,int a,int b,int t,byte *v,uint *colors){
 float f=scale/160.f, mx=(W-240*f)*.5f, my=(H-scale)*.5f;
 float x0=mx+q->x0*f,x1=mx+q->x1*f,y0=my+q->y0*f,y1=my+q->y1*f,hh=q->h*f;
 if(x1-x0<.01f||hh<.01f)return;
 int full=a&8192, i0=(int)x0-1, i1=(int)x1+2;
 if(i0<0)i0=0; if(i1>W)i1=W;
 float slope=(y1-y0)/(x1-x0), inv=1.f/(x1-x0), ih=1.f/hh;
 for(int i=i0;i<i1;i++){
  float cx=i+.5f, fx=1;
  if(q->l){if(cx<x0)continue;} else fx=clamp01(i+1-x0);
  if(q->r){if(cx>=x1)continue;} else fx*=clamp01(x1-i);
  if(fx<=0)continue;
  float uc=cx<x0?x0:cx>x1?x1:cx;
  float bot=y0+(uc-x0)*slope, top=bot-hh;
  int U=(int)((uc-x0)*inv*w); if(U>=w)U=w-1; if(U<0)U=0;
  int j0=(int)top, j1=(int)bot+1; if(j0<0)j0=0; if(j1>H)j1=H;
  for(int j=j0;j<j1;j++){
   float lo=j>top?j:top, hi=j+1<bot?j+1:bot, fy=hi-lo;
   if(fy<=0)continue;
   int V=(int)(((lo+hi)*.5f-top)*ih*32); if(V<0)V=0; if(V>31)V=31; if(V>=h)V=h-1;
   int p=(((V>>3)*(w>>3)+(U>>3))*64+(V&7)*8+(U&7));
   int k=v[65536+(((t&1023)*32+(full?p:p/2))&32767)];
   if(!full)k=(k>>(4*(U&1)))&15;
   if(!k)continue;
   uint c=colors[256+(full?0:(t>>12)*16)+k];
   int al=(int)(fx*fy*256.f+.5f);
   out[j*W+i]=al>=256?c:mix(out[j*W+i],c,al);
  }
 }
}
static int ox(int b){int x=b&511;return x>=352?x-512:x;}
/* battle/large.py garde les combattants de -52 a 197 : morceaux du haut (32 de haut) jusqu'a 197, du bas et ombres (16 de haut) jusqu'a 237 ;
   le reste comme sur la console. */
static int oy(int a,int b,int t){
 int y=a&255,ui=(t&1023)>=0x340&&!(a&256),h=dims[(a>>14)%3][2*(b>>14)+1];
 return y>=((a&768)==768?176:!ui&&h==32?199:!ui&&h==16?238:160)?y-256:y;
}
static int diff(int a){return a<0?-a:a;}
static int active(word *s){return (s[0]&768)!=512 && (s[0]>>14)!=3;}
static int fixed_ui(word *s){return (s[2]&1023)>=0x340 && !(s[0]&256);}
// Match by tile, shape and palette, independent of changes in OAM depth order.
static word *match(word *p,word *o){
 int best=25*25;word *q=0;
 for(int k=0;k<128;k++,o+=4){
  if(!active(o)||((o[2]^p[2])&0xf3ff)||((p[0]^o[0])&0xe300)||((p[1]^o[1])&0xc000))continue;
  if(!(p[0]&256)&&((p[1]^o[1])&0x3000))continue;
  int dx=ox(o[1])-ox(p[1]),dy=oy(o[0],o[1],o[2])-oy(p[0],p[1],p[2]),dist=dx*dx+dy*dy;
  if(dist<best){q=o;best=dist;}
 }
 return q;
}
static short avg(int a,int b){return (a+b)/2;}
static int valid(word *r){return (r[0]&0xcc7)==0xc42 && r[6]==40066 && r[7]==40583;}
static inline __attribute__((always_inline)) int raster(uint *out,int W,int H,word *reg,word *pal,byte *v,word *o,word *next,word *objs,int scale,const Quad *quads,const byte *rep){
 if(!valid(reg))return 0;
 int xs[2048]; int margin=(W-3*scale/2)/2,offset=(H-scale)/2;
 for(int i=0;i<W;i++)xs[i]=pos(i-margin,scale);
 uint colors[512];
 for(int i=0;i<512;i++){
  int p=pal[i],r=p&31,g=p>>5&31,b=p>>10&31;
  colors[i]=((r*255/31)<<16)|((g*255/31)<<8)|(b*255/31);
 }
 for(int z=3;z>=0;z--){
  if(z>=2){
   Matrix m=*(Matrix*)(reg+16+(z-2)*8);
   if(next){
    Matrix q=*(Matrix*)(next+16+(z-2)*8);
    m.x+=(q.x-m.x)/2;m.y+=(q.y-m.y)/2;
    m.a=avg(m.a,q.a);m.b=avg(m.b,q.b);m.c=avg(m.c,q.c);m.d=avg(m.d,q.d);
   }
   byte *map=v+((reg[4+z]>>8)&31)*2048,*tiles=v+((reg[4+z]>>2)&3)*16384;
   byte *flat=flat2[z-2];
   for(int row=0;row<64;row++)
    for(int col=0;col<64;col++){
     byte *src=tiles+64*map[row*64+col];
     byte *dst=flat+row*4096+col*8;
     for(int line=0;line<8;line++)__builtin_memcpy(dst+line*512,src+line*8,8);
    }
   int q=10240/scale; /* quart de pixel de sortie, en 1/256 de pixel natif */
   int ax=q*m.a,cx=q*m.c,bx=q*m.b,dx_=q*m.d;
   #pragma omp parallel for num_threads(4) schedule(static)
   for(int j=0;j<H;j++){
    int y=pos(j-offset,scale);
    int baseX=(int)((uint)m.x<<8)+y*m.b,baseY=(int)((uint)m.y<<8)+y*m.d;
    for(int i=0;i<W;i++){
     int x=xs[i],X=baseX+x*m.a,Y=baseY+x*m.c;
     int k0=0,k1=0,k2=0,k3=0,U,V;
#define SMP(k,du,dv) U=(X+(du))>>16;V=(Y+(dv))>>16;if((uint)(U|V)<512)k=flat[V*512+U];
     SMP(k0,-ax-bx,-cx-dx_) SMP(k1,ax+bx,cx+dx_)
     SMP(k2,ax-bx,cx-dx_) SMP(k3,-ax+bx,-cx+dx_)
     uint *d=out+j*W+i;
     if(k0==k1&&k0==k2&&k0==k3){if(z==3||k0)*d=colors[k0];continue;}
     uint under=*d;
     uint c0=(z==3||k0)?colors[k0]:under,c1=(z==3||k1)?colors[k1]:under;
     uint c2=(z==3||k2)?colors[k2]:under,c3=(z==3||k3)?colors[k3]:under;
     *d=mix(mix(c0,c1,128),mix(c2,c3,128),128);
    }
   }
  }
  if(!(reg[0]&4096))continue;
  for(int n=127;n>=0;n--){
   int a=o[n*4],b=o[n*4+1],t=o[n*4+2],shape=a>>14,sz=b>>14;
   if(shape==3||(a&768)==512||((t>>10)&3)!=z||(a&3072)==2048)continue;
   int w=dims[shape][2*sz],h=dims[shape][2*sz+1],dbl=(a&768)==768;
   if(quads&&quads[n].on){quad(out,W,H,scale,quads+n,w,h,a,b,t,v,colors);continue;}
   int x=ox(b),y=oy(a,b,t);
   int bw=w<<dbl,bh=h<<dbl,aff=a&256,full=a&8192;
   short *m=(short*)o+((b>>9)&31)*16+3;
   int ui=fixed_ui(o+n*4)||(rep&&rep[n]&64),size=ui?H:scale,mx=(W-size*3/2)/2,my=(H-size)/2;
   int sx=x*256,sy=y*256;
   short mat[13];
   if(next&&!ui){
    word *q=match(o+n*4,objs);
    if(q){
     sx+=(ox(q[1])-x)*128;sy+=(oy(q[0],q[1],q[2])-y)*128;
     if(aff){
      short *b2=(short*)objs+((q[1]>>9)&31)*16+3;
      int ok=1;
      for(int k=0;k<=12;k+=4){
       if(diff(m[k]-b2[k])>192)ok=0;
       mat[k]=avg(m[k],b2[k]);
      }
      if(ok)m=mat;
     }
    }
   }
   /* ombre d'un perso (4 tailles, 32x16, palette 4) : transparente, le sol reste visible */
   int ombre=!ui&&!aff&&!full&&shape==1&&sz==2&&(t>>12)==4&&(t&1023)>=0x90&&(t&1023)<0xb0&&!(t&7);
   int l=mx+sx*size/40960-2,r=mx+(sx+bw*256)*size/40960+2;
   int top=my+sy*size/40960-2,end=my+(sy+bh*256)*size/40960+2;
   /* papier peint : le sprite d'interface en bout de rangee se repete jusqu'au bord de l'image */
   int repg=ui&&rep?rep[n]&1:0,repd=ui&&rep?rep[n]&2:0;
   /* panneau en 16/9 : ce qui y glisse n'est pas coupe a l'ancien cadre de 240 */
   int libre=ui&&rep?rep[n]&128:0;
   /* titre du panneau : morceaux precedents, puis premiere colonne (bande sans lettre) jusqu'au bord */
   int titre=ui&&rep?rep[n]&4:0,avant=titre?(rep[n]>>3)&7:0;
   if(titre){l=0;if(r<mx)r=mx;}
   if(repg){l=0;if(r<mx)r=mx;}if(repd){r=W;if(l>W-mx)l=W-mx;}
   if(l<0)l=0;if(r>W)r=W;if(top<0)top=0;if(end>H)end=H;
   for(int j=top;j<end;j++){
    int dy=pos(j-my,size)-sy+128;
    if((uint)dy>=bh*256)continue;
    for(int i=l;i<r;i++){
     if(ui&&!libre&&((i<mx&&!repg&&!titre)||(i>=W-mx&&!repd)))continue;
     int dx=(ui?pos(i-mx,H):xs[i])-sx+128;
     if((repg&&(dx<0||i<mx))||(repd&&(dx>=bw*256||i>=W-mx))){dx%=bw*256;if(dx<0)dx+=bw*256;}
     int tn=t&1023;
     if(titre&&dx<0){int q=(-dx+bw*256-1)/(bw*256);if(q>avant){q=avant;dx=0;}else dx+=q*bw*256;tn-=q*8;}
     if((uint)dx>=bw*256)continue;
     int X=dx>>8,Y=dy>>8;
     if(aff){
      int u=dx-bw*128-128,s=dy-bh*128-128;
      X=(m[0]*u+m[4]*s+w*32768)>>16;
      Y=(m[8]*u+m[12]*s+h*32768)>>16;
      if((uint)X>=w||(uint)Y>=h)continue;
     }else{if(b&4096)X=w-1-X;if(b&8192)Y=h-1-Y;}
     int p=(((Y>>3)*(w>>3)+(X>>3))*64+(Y&7)*8+(X&7));
     int k=v[65536+((tn*32+(full?p:p/2))&32767)];
     if(!full)k=(k>>(4*(X&1)))&15;
     if(k){uint c=colors[256+(full?0:(t>>12)*16)+k],*d=out+j*W+i;*d=ombre&&!((c&0xff)>64||(c>>8&0xff)>64||(c>>16&0xff)>64)?mix(*d,c,136):c;}
    }
   }
  }
 }
 return 1;
}

__declspec(dllexport) int draw(uint *out,int W,int H,int size,word *reg,word *pal,byte *v,word *o,word *next,word *objs,const Quad *quads,const byte *rep){
 if(next){
  Matrix *a=(Matrix*)(reg+16),*b=(Matrix*)(next+16);
  if(!valid(next)||diff(a->x-b->x)>8192||diff(a->y-b->y)>8192||diff(a->a-b->a)>60)next=0;
 }
 int ok=raster(out,W,H,reg,pal,v,o,next,objs,size,quads,rep);
 return ok?(next?2:1):0;
}

/* Carte de la ville (mode histoire) en vue elargie : les trois couches de 512 x 512 sont entieres en
   memoire ; la vue (W x H points du jeu) reste dans la ville. Les sprites de la carte sont decales
   comme le decor ; ceux de l'interface (semi-transparents : nom du lieu) restent centres. */
__declspec(dllexport) void carte(uint *out,int W,int H,word *reg,word *pal,byte *v,word *o,int camx,int camy){
 uint colors[512];
 for(int i=0;i<512;i++){
  int p=pal[i],r=p&31,g=p>>5&31,b=p>>10&31;
  colors[i]=((r*255/31)<<16)|((g*255/31)<<8)|(b*255/31);
 }
 for(int i=0;i<W*H;i++)out[i]=colors[0];
 int vx=reg[8+2]&511, vy=reg[8+3]&511;            /* defilement du jeu (BG1) */
 for(int z=3;z>=0;z--){
  for(int bg=3;bg>=1;bg--){
   int cnt=reg[4+bg];
   if((cnt&3)!=z||!(reg[0]&(256<<bg))||(cnt>>14)!=3)continue;
   word *map=(word*)(v+((cnt>>8)&31)*2048);
   byte *tiles=v+((cnt>>2)&3)*16384;
   for(int j=0;j<H;j++){
    int y=(j+camy)&511;
    for(int i=0;i<W;i++){
     int x=(i+camx)&511;
     int e=map[((y>>8)*2+(x>>8))*1024+((y>>3)&31)*32+((x>>3)&31)];
     int tx=x&7,ty=y&7; if(e&1024)tx=7-tx; if(e&2048)ty=7-ty;
     int k=(tiles[(e&1023)*32+ty*4+tx/2]>>(4*(tx&1)))&15;      /* 16 couleurs */
     if(k)out[j*W+i]=colors[(e>>12)*16+k];
    }
   }
  }
  for(int n=127;n>=0;n--){
   int a=o[n*4],b=o[n*4+1],t=o[n*4+2],shape=a>>14,sz=b>>14;
   if(shape==3||(a&768)==512||((t>>10)&3)!=z||(a&3072)==2048)continue;
   int w=dims[shape][2*sz],h=dims[shape][2*sz+1],dbl=(a&768)==768,aff=a&256,full=a&8192;
   int bw=w<<dbl,bh=h<<dbl,x=ox(b);
   int fixe=(a&3072)==1024&&(t&1023)>=400&&(t&1023)<496;
   if(!fixe){x=b&511; if(x>=camx-vx+W+8)x-=512;}    /* meme principe en largeur, pour les vues de plus de 320 */
   if((a&255)==160&&(a&768)!=768)continue;             /* sprites ranges par le jeu, juste sous son ecran */
   /* 8 bits pour y : la coupure suit la vue (bas de vue), pour qu'aucun passant du bas ne reapparaisse en haut */
   int coupe=(a&768)==768||!fixe?176:160;
   if(!fixe&&camy-vy+H>coupe)coupe=camy-vy+H;
   int y=(a&255)>=coupe?(a&255)-256:(a&255);
   int sx=fixe?x+(W-240)/2:x+vx-camx, sy=fixe?y:y+vy-camy;
   short *m=(short*)o+((b>>9)&31)*16+3;
   for(int j=0;j<bh;j++){
    if(sy+j<0||sy+j>=H)continue;
    for(int i=0;i<bw;i++){
     if(sx+i<0||sx+i>=W)continue;
     int X,Y;
     if(aff){
      int u=i-bw/2,s=j-bh/2;
      X=(m[0]*u+m[4]*s+w*128)>>8;Y=(m[8]*u+m[12]*s+h*128)>>8;
      if((uint)X>=w||(uint)Y>=h)continue;
     }else{X=b&4096?w-1-i:i;Y=b&8192?h-1-j:j;}
     int p=(((Y>>3)*(w>>3)+(X>>3))*64+(Y&7)*8+(X&7));
     int k=v[65536+(((t&1023)*32+(full?p:p/2))&32767)];
     if(!full)k=(k>>(4*(X&1)))&15;
     if(k)out[(sy+j)*W+sx+i]=colors[256+(full?0:(t>>12)*16)+k];
    }
   }
  }
 }
}
