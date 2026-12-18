// GPU program of the finder. Compiled to PTX with ptx.py, loaded by src/net.rs.
// Integer GEMM: weights stay packed (4/5/6 bit two's complement + one scale per 64), inputs are int8 with one scale per row and 64 columns.
typedef unsigned short b16; typedef unsigned int u32; typedef unsigned char u8; typedef unsigned long long u64;
#define GK extern "C" __global__ void
#define DF __device__ __forceinline__
DF float F(b16 x){ return __uint_as_float(((u32)x)<<16); }
DF b16 B(float f){ u32 u=__float_as_uint(f); return (b16)((u+0x7fffu+((u>>16)&1u))>>16); }
DF u32 B2(float a,float b){ return (u32)B(a)|((u32)B(b)<<16); }
DF float lo(u32 v){ return __uint_as_float(v<<16); }
DF float hi(u32 v){ return __uint_as_float(v&0xffff0000u); }
DF float silu(float x){ return x/(1.f+expf(-x)); }
DF float gelut(float x){ return .5f*x*(1.f+tanhf(.7978845608f*(x+.044715f*x*x*x))); }
DF float gelue(float x){ return .5f*x*(1.f+erff(x*.70710678f)); }
DF float h2f(u32 h){ float r; asm("cvt.f32.f16 %0, %1;":"=f"(r):"h"((unsigned short)h)); return r; }
// Weights, in records of 32 outputs x 64 inputs (G = K/64 of them per 32 outputs), thread-major so that one wide load feeds one thread:
//   nib[N/32][G][32][4][2] u32, ext5[N/32][G/2][32][4] u32, ext6[N/32][G][32][4] u32, sc[N/32][G][4][4][2] half
// The four 4-byte words A B C D a thread needs (top bits of each byte, two's complement):
//   4 bit: A4C4 B4D4     5 bit: A5C3 B5D3 + C2D2 for two records     6 bit: A6D2 B6D2 C6D2
DF int4 ldg4(const void* p){ int4 r; asm volatile("ld.global.nc.v4.b32 {%0,%1,%2,%3},[%4];":"=r"(r.x),"=r"(r.y),"=r"(r.z),"=r"(r.w):"l"(p)); return r; }
DF float4 ldgf4(const void* p){ float4 r; asm volatile("ld.global.nc.v4.f32 {%0,%1,%2,%3},[%4];":"=f"(r.x),"=f"(r.y),"=f"(r.z),"=f"(r.w):"l"(p)); return r; }
template<int BITS> DF void dec(u32 x,u32 y,u32 e,int p,u32* b){
  if(BITS==4){ b[0]=x&0xf0f0f0f0u; b[1]=y&0xf0f0f0f0u; b[2]=(x<<4)&0xf0f0f0f0u; b[3]=(y<<4)&0xf0f0f0f0u; }
  if(BITS==5){ b[0]=x&0xf8f8f8f8u; b[1]=y&0xf8f8f8f8u; u32 c=p?e>>1:e<<3,d=p?e>>3:e<<1; b[2]=((x<<5)&0xe0e0e0e0u)|(c&0x18181818u); b[3]=((y<<5)&0xe0e0e0e0u)|(d&0x18181818u); }
  if(BITS==6){ b[0]=x&0xfcfcfcfcu; b[1]=y&0xfcfcfcfcu; b[2]=e&0xfcfcfcfcu; b[3]=((x<<6)&0xc0c0c0c0u)|((y<<4)&0x30303030u)|((e<<2)&0x0c0c0c0cu); } }
DF void mmai(int* c,int4 a,u32 b0,u32 b1,int4 z){ asm volatile("mma.sync.aligned.m16n8k32.row.col.s32.s8.s8.s32 {%0,%1,%2,%3},{%4,%5,%6,%7},{%8,%9},{%10,%11,%12,%13};":"=r"(c[0]),"=r"(c[1]),"=r"(c[2]),"=r"(c[3]):"r"(a.x),"r"(a.y),"r"(a.z),"r"(a.w),"r"(b0),"r"(b1),"r"(z.x),"r"(z.y),"r"(z.z),"r"(z.w)); }
DF void mmac(int* c,int4 a,u32 b0,u32 b1){ asm volatile("mma.sync.aligned.m16n8k32.row.col.s32.s8.s8.s32 {%0,%1,%2,%3},{%4,%5,%6,%7},{%8,%9},{%0,%1,%2,%3};":"+r"(c[0]),"+r"(c[1]),"+r"(c[2]),"+r"(c[3]):"r"(a.x),"r"(a.y),"r"(a.z),"r"(a.w),"r"(b0),"r"(b1)); }
// int8 inputs in tiles of 16 rows x 32 columns, thread-major: X[m/16][k/32][(m%8)*4+(k/4)%4][(k/16)%2][(m/8)%2][k%4]; scales SX[m/32][k/64][m%8][(m/8)%4]
DF u32* tw(u8* y,long r,int k4,int K){ return (u32*)(y+(r>>4)*16*K+(long)(k4>>3)*512+(((int)(r&7)*4+(k4&3))*16+(((k4>>2)&1)*2+(int)((r>>3)&1))*4)); }
DF float* ts(float* s,long r,int g,int G){ return s+(r>>5)*G*32+g*32+(r&7)*4+((r>>3)&3); }
DF u32 q4(const float* v,float is){ u32 z=0; for(int c=0;c<4;c++) z|=((u32)__float2int_rn(v[c]*is)&255u)<<(8*c); return z; }
// No shared memory or barriers in the main loop: every warp runs on its own and the L1 cache does the sharing.
// MODE 0 plain, 1 add residual, 2 swiglu->int8, 3 gelu(tanh)->int8, 4 gelu(erf)->int8
template<int BITS,int MODE,int WM,int WN> DF void run(const u8* __restrict__ X,const float* __restrict__ SX,const u32* __restrict__ W,const u32* __restrict__ E,const u32* __restrict__ SC,void* __restrict__ out,float* __restrict__ outs,const float* __restrict__ bias,float gs,int M,int N,int K,int NS,int PN,int SP){
  const int RT=2,CT=4,BM=WM*32,BN=WN*32,TH=WM*WN*32; const int G=K>>6; int tid=threadIdx.x,t=tid&31,wp_=tid>>5,wm=wp_%WM,wn=wp_/WM,bx,by; { const int MT=(M+BM-1)/BM,NT=N/BN,tot=MT*NT; if(NS>0){ int S_=(tot+NS-1)/NS,id=(int)(blockIdx.x%NS)*S_+blockIdx.x/NS; if(id>=tot) return; int col=id/(MT*PN),in=id-col*MT*PN,w_=min(PN,NT-col*PN); bx=in/w_; by=col*PN+in%w_; } else { bx=blockIdx.x%MT; by=blockIdx.x/MT; } }
  const int b0_=bx*BM,r0=wm*32,m0=b0_+r0,c0=by*(BN/8)+wn*CT;
  float acc[RT][CT][4]; for(int i=0;i<RT;i++)for(int j=0;j<CT;j++)for(int k=0;k<4;k++)acc[i][j][k]=0.f;
  const u8* xp=X+(long)m0*K+t*16,*xq=xp+(long)16*K; const float* sp=SX+(long)m0*G+(t>>2)*4; long c32=c0>>2; const u32* wp=W+c32*G*256+t*8; const u32* ep=BITS==5?E+c32*(G>>1)*128+t*4:E+c32*G*128+t*4; const u32* cp=SC+c32*G*16+(t&3)*4; const int4 mg=make_int4(0x4B400000,0x4B400000,0x4B400000,0x4B400000);
  struct St{ int4 a[RT][2]; float4 r; int4 w0,w1,e,s; } S[2]; int4 n5,x5;
  #define LD(q,g) { q.a[0][0]=ldg4(xp+(g)*1024); q.a[0][1]=ldg4(xp+(g)*1024+512); q.a[1][0]=ldg4(xq+(g)*1024); q.a[1][1]=ldg4(xq+(g)*1024+512); q.r=ldgf4(sp+(g)*32); q.w0=ldg4(wp+(g)*256); q.w1=ldg4(wp+(g)*256+4); q.s=ldg4(cp+(g)*16); if(BITS==6) q.e=ldg4(ep+(g)*128); }
  #define CJ(q,g,j,wx,wy,ee,ss) { u32 b[4]; dec<BITS>(wx,wy,ee,(g)&1,b); float s0=h2f((ss)&0xffff),s1=h2f((u32)(ss)>>16),z0=-12582912.f*s0,z1=-12582912.f*s1; int c[RT][4]; \
      mmai(c[0],q.a[0][0],b[0],b[1],mg); mmai(c[1],q.a[1][0],b[0],b[1],mg); mmac(c[0],q.a[0][1],b[2],b[3]); mmac(c[1],q.a[1][1],b[2],b[3]); \
      for(int i=0;i<RT;i++){ float rx=i?q.r.z:q.r.x,ry=i?q.r.w:q.r.y; acc[i][j][0]=__fmaf_rn(__fmaf_rn(__int_as_float(c[i][0]),s0,z0),rx,acc[i][j][0]); acc[i][j][1]=__fmaf_rn(__fmaf_rn(__int_as_float(c[i][1]),s1,z1),rx,acc[i][j][1]); acc[i][j][2]=__fmaf_rn(__fmaf_rn(__int_as_float(c[i][2]),s0,z0),ry,acc[i][j][2]); acc[i][j][3]=__fmaf_rn(__fmaf_rn(__int_as_float(c[i][3]),s1,z1),ry,acc[i][j][3]); } }
  #define CP(q,g) { int4 e_=BITS==5?x5:q.e; CJ(q,g,0,q.w0.x,q.w0.y,e_.x,q.s.x) CJ(q,g,1,q.w0.z,q.w0.w,e_.y,q.s.y) CJ(q,g,2,q.w1.x,q.w1.y,e_.z,q.s.z) CJ(q,g,3,q.w1.z,q.w1.w,e_.w,q.s.w) }
  #define LD5(g) if(BITS==5) n5=ldg4(ep+((g)>>1)*128);
  for(int g=0;g<G;g+=2){ LD(S[0],g) LD5(g) if(BITS==5) x5=n5; CP(S[0],g) LD(S[0],g+1) CP(S[0],g+1) }
  if(MODE<2){ u32* o=(u32*)out; int st=N,n0=0; if(c0*8>=SP){ o+=(long)M*SP/2; st=N-SP; n0=SP; } else st=SP<N?SP:N;
    for(int j=0;j<CT;j++){ int n=(c0+j)*8+(t&3)*2; float b0=0,b1=0; if(bias){b0=bias[n];b1=bias[n+1];}
      for(int i=0;i<RT;i++)for(int h=0;h<2;h++){ int m=m0+i*16+h*8+(t>>2); if(m<M){ u32* q=o+((long)m*st+n-n0)/2; float x=acc[i][j][2*h]*gs+b0,y=acc[i][j][2*h+1]*gs+b1; if(MODE==1){ u32 v=*q; x+=lo(v); y+=hi(v); } *q=B2(x,y); } } }
  } else { extern __shared__ __align__(16) u32 o[];
    for(int j=0;j<CT;j++){ int n=(c0+j)*8+(t&3)*2; float b0=0,b1=0; if(bias){b0=bias[n];b1=bias[n+1];}
      for(int i=0;i<RT;i++)for(int h=0;h<2;h++){ float x=acc[i][j][2*h]*gs+b0,y=acc[i][j][2*h+1]*gs+b1; if(MODE==3){x=gelut(x);y=gelut(y);} if(MODE==4){x=gelue(x);y=gelue(y);} o[(r0+i*16+h*8+(t>>2))*(BN/2)+((wn*CT+j)*8+(t&3)*2)/2]=B2(x,y); } }
    __syncthreads();
    const int OG=(MODE==2?BN/2:BN)/64; int NO=MODE==2?N/2:N;   // a pair of threads per row and group of 64 outputs
    for(int i=tid;i<BM*OG*2;i+=TH){ int hf=i&1,gr=(i>>1)%OG,r=(i>>1)/OG; float v[32],mx=0; const u32* q=o+r*(BN/2)+gr*(MODE==2?64:32)+hf*16;
      for(int k=0;k<16;k++){ u32 p=q[k]; float x=lo(p),y=hi(p); if(MODE==2){ u32 z=q[k+32]; x=F(B(silu(x)*lo(z))); y=F(B(silu(y)*hi(z))); } v[2*k]=x; v[2*k+1]=y; mx=fmaxf(mx,fmaxf(fabsf(x),fabsf(y))); }
      mx=fmaxf(mx,__shfl_xor_sync(0xffffffffu,mx,1)); float is=mx>0.f?127.f/mx:0.f; int m=b0_+r; if(m>=M) is=0.f;
      int gg=by*OG+gr; u32* d=tw((u8*)out,m,gg*16+hf*8,NO); for(int c=0;c<4;c++){ d[c*4]=q4(v+4*c,is); d[c*4+2]=q4(v+16+4*c,is); } if(!hf) *ts(outs,m,gg,NO/64)=mx*(1.f/127.f); }
  }
}
// The same product for few rows (questions): 32 rows per block, and KS warps share the inputs of every tile, each warp one KS-th of them, so that many more warps run.
// The warps add their sums up in shared memory, then the first WN warps finish as above. Shared: float [32][BN], then (modes 2 to 4) the bf16 tile
template<int BITS,int MODE,int WN,int KS> DF void runk(const u8* __restrict__ X,const float* __restrict__ SX,const u32* __restrict__ W,const u32* __restrict__ E,const u32* __restrict__ SC,void* __restrict__ out,float* __restrict__ outs,const float* __restrict__ bias,float gs,int M,int N,int K,int SP){
  const int RT=2,CT=4,BN=WN*32,TH=WN*KS*32,G=K>>6; int tid=threadIdx.x,t=tid&31,wp_=tid>>5,wn=wp_%WN,ks=wp_/WN,by=blockIdx.x;
  const int b0_=blockIdx.y*32,m0=b0_,c0=by*(BN/8)+wn*CT;
  extern __shared__ __align__(16) u32 o[]; float* red=(float*)o; for(int i=tid;i<32*BN;i+=TH) red[i]=0.f;
  float acc[RT][CT][4]; for(int i=0;i<RT;i++)for(int j=0;j<CT;j++)for(int k=0;k<4;k++)acc[i][j][k]=0.f;
  const u8* xp=X+(long)m0*K+t*16,*xq=xp+(long)16*K; const float* sp=SX+(long)m0*G+(t>>2)*4; long c32=c0>>2; const u32* wp=W+c32*G*256+t*8; const u32* ep=BITS==5?E+c32*(G>>1)*128+t*4:E+c32*G*128+t*4; const u32* cp=SC+c32*G*16+(t&3)*4; const int4 mg=make_int4(0x4B400000,0x4B400000,0x4B400000,0x4B400000);
  struct St{ int4 a[RT][2]; float4 r; int4 w0,w1,e,s; } S[2]; int4 n5,x5;
  const int per=(G+2*KS-1)/(2*KS)*2,g0=ks*per,g1=min(G,g0+per);
  for(int g=g0;g<g1;g+=2){ LD(S[0],g) LD5(g) if(BITS==5) x5=n5; CP(S[0],g) LD(S[0],g+1) CP(S[0],g+1) }
  __syncthreads();
  for(int i=0;i<RT;i++)for(int j=0;j<CT;j++)for(int h=0;h<2;h++)for(int e=0;e<2;e++) atomicAdd(red+(i*16+h*8+(t>>2))*BN+(wn*CT+j)*8+(t&3)*2+e,acc[i][j][2*h+e]);
  __syncthreads();
  if(!ks) for(int i=0;i<RT;i++)for(int j=0;j<CT;j++)for(int h=0;h<2;h++)for(int e=0;e<2;e++) acc[i][j][2*h+e]=red[(i*16+h*8+(t>>2))*BN+(wn*CT+j)*8+(t&3)*2+e];
  if(MODE<2){ if(ks) return; u32* o=(u32*)out; int st=N,n0=0; if(c0*8>=SP){ o+=(long)M*SP/2; st=N-SP; n0=SP; } else st=SP<N?SP:N;
    for(int j=0;j<CT;j++){ int n=(c0+j)*8+(t&3)*2; float b0=0,b1=0; if(bias){b0=bias[n];b1=bias[n+1];}
      for(int i=0;i<RT;i++)for(int h=0;h<2;h++){ int m=m0+i*16+h*8+(t>>2); if(m<M){ u32* q=o+((long)m*st+n-n0)/2; float x=acc[i][j][2*h]*gs+b0,y=acc[i][j][2*h+1]*gs+b1; if(MODE==1){ u32 v=*q; x+=lo(v); y+=hi(v); } *q=B2(x,y); } } }
  } else { u32* o2=o+32*BN;
    if(!ks) for(int j=0;j<CT;j++){ int n=(c0+j)*8+(t&3)*2; float b0=0,b1=0; if(bias){b0=bias[n];b1=bias[n+1];}
      for(int i=0;i<RT;i++)for(int h=0;h<2;h++){ float x=acc[i][j][2*h]*gs+b0,y=acc[i][j][2*h+1]*gs+b1; if(MODE==3){x=gelut(x);y=gelut(y);} if(MODE==4){x=gelue(x);y=gelue(y);} o2[(i*16+h*8+(t>>2))*(BN/2)+((wn*CT+j)*8+(t&3)*2)/2]=B2(x,y); } }
    __syncthreads();
    const int OG=(MODE==2?BN/2:BN)/64; int NO=MODE==2?N/2:N;
    for(int i=tid;i<32*OG*2;i+=TH){ int hf=i&1,gr=(i>>1)%OG,r=(i>>1)/OG; float v[32],mx=0; const u32* q=o2+r*(BN/2)+gr*(MODE==2?64:32)+hf*16;
      for(int k=0;k<16;k++){ u32 p=q[k]; float x=lo(p),y=hi(p); if(MODE==2){ u32 z=q[k+32]; x=F(B(silu(x)*lo(z))); y=F(B(silu(y)*hi(z))); } v[2*k]=x; v[2*k+1]=y; mx=fmaxf(mx,fmaxf(fabsf(x),fabsf(y))); }
      mx=fmaxf(mx,__shfl_xor_sync(0xffffffffu,mx,1)); float is=mx>0.f?127.f/mx:0.f; int m=b0_+r; if(m>=M) is=0.f;
      int gg=by*OG+gr; u32* d=tw((u8*)out,m,gg*16+hf*8,NO); for(int c=0;c<4;c++){ d[c*4]=q4(v+4*c,is); d[c*4+2]=q4(v+16+4*c,is); } if(!hf) *ts(outs,m,gg,NO/64)=mx*(1.f/127.f); }
  }
}
#define INSK(b,m,wn,ks) extern "C" __global__ void __launch_bounds__(wn*ks*32,2) igk_##b##_##m(const u8* X,const float* SX,const u32* W,const u32* E,const u32* SC,void* o,float* os,const float* bias,float gs,int M,int N,int K,int SP){ runk<b,m,wn,ks>(X,SX,W,E,SC,o,os,bias,gs,M,N,K,SP); }
INSK(4,0,1,8) INSK(4,1,1,8) INSK(4,2,4,2)
#define INST(b,m,wm,wn) GK ig_##b##_##m##_##wm##_##wn(const u8* X,const float* SX,const u32* W,const u32* E,const u32* SC,void* o,float* os,const float* bias,float gs,int M,int N,int K,int NS,int PN,int SP){ run<b,m,wm,wn>(X,SX,W,E,SC,o,os,bias,gs,M,N,K,NS,PN,SP); }

// ---- helpers: one warp per row or head, no barriers ----
DF float wsum(float a){ for(int i=1;i<32;i<<=1) a+=__shfl_xor_sync(~0u,a,i); return a; }
DF void un4(int4 q,float* v){ v[0]=lo(q.x);v[1]=hi(q.x);v[2]=lo(q.y);v[3]=hi(q.y);v[4]=lo(q.z);v[5]=hi(q.z);v[6]=lo(q.w);v[7]=hi(q.w); }
DF int4 pk4(const float* v){ return make_int4(B2(v[0],v[1]),B2(v[2],v[3]),B2(v[4],v[5]),B2(v[6],v[7])); }
#define WARP(M) int r=blockIdx.x*(blockDim.x>>5)+(threadIdx.x>>5),t=threadIdx.x&31; if(r>=(M)) return;
// rms norm of a 1024 row -> int8 tiles and, if asked, bf16. thread t owns columns 256k+8t..+7, so every load is contiguous
DF void put8(u8* y,float* s,long r,int k8,int K,const float* v){ float mx=0; for(int i=0;i<8;i++) mx=fmaxf(mx,fabsf(v[i])); for(int i=1;i<8;i<<=1) mx=fmaxf(mx,__shfl_xor_sync(~0u,mx,i)); float is=mx>0?127.f/mx:0.f; u32* d=tw(y,r,k8*2,K); d[0]=q4(v,is); d[4]=q4(v+4,is); if(!(k8&7)) *ts(s,r,k8>>3,K/64)=mx/127.f; }
GK rmsq(const u32* __restrict__ x,const float* __restrict__ w,u8* __restrict__ y,float* __restrict__ s,u32* __restrict__ n,int M){
  WARP(M) const int4* p=(const int4*)(x+(long)r*512)+t; float v[4][8],a=0; for(int k=0;k<4;k++){ un4(p[k*32],v[k]); for(int i=0;i<8;i++) a+=v[k][i]*v[k][i]; }
  float q=rsqrtf(wsum(a)/1024.f+1e-6f); for(int k=0;k<4;k++){ const float4* wp=(const float4*)(w+k*256+t*8); float4 c=wp[0],d=wp[1]; v[k][0]*=q*(1.f+c.x);v[k][1]*=q*(1.f+c.y);v[k][2]*=q*(1.f+c.z);v[k][3]*=q*(1.f+c.w);v[k][4]*=q*(1.f+d.x);v[k][5]*=q*(1.f+d.y);v[k][6]*=q*(1.f+d.z);v[k][7]*=q*(1.f+d.w);
    if(n) ((int4*)(n+(long)r*512))[t+k*32]=pk4(v[k]); if(y) put8(y,s,r,k*32+t,1024,v[k]); }
}
// layer norm of a 768 row -> int8 tiles. mg=4 joins four patches into one 3072 row
GK lnq(const u32* __restrict__ x,const float* __restrict__ w,const float* __restrict__ bi,u8* __restrict__ y,float* __restrict__ s,int M,int mg){
  WARP(M) const int4* p=(const int4*)(x+(long)r*384)+t; float v[3][8],a=0; for(int k=0;k<3;k++){ un4(p[k*32],v[k]); for(int i=0;i<8;i++) a+=v[k][i]; } float m=wsum(a)/768.f; a=0; for(int k=0;k<3;k++) for(int i=0;i<8;i++){ v[k][i]-=m; a+=v[k][i]*v[k][i]; }
  float q=rsqrtf(wsum(a)/768.f+1e-6f); for(int k=0;k<3;k++){ const float4* wp=(const float4*)(w+k*256+t*8),*bp=(const float4*)(bi+k*256+t*8); float4 c=wp[0],d=wp[1],e=bp[0],f=bp[1]; float* u=v[k]; u[0]=u[0]*q*c.x+e.x;u[1]=u[1]*q*c.y+e.y;u[2]=u[2]*q*c.z+e.z;u[3]=u[3]*q*c.w+e.w;u[4]=u[4]*q*d.x+f.x;u[5]=u[5]*q*d.y+f.y;u[6]=u[6]*q*d.z+f.z;u[7]=u[7]*q*d.w+f.w;
    put8(y,s,r/mg,(r%mg)*96+k*32+t,768*mg,u); }
}
// bf16 [M,K] -> int8 tiles
GK q8(const u32* __restrict__ x,u8* __restrict__ y,float* __restrict__ s,int M,int K){
  long id=(long)blockIdx.x*blockDim.x+threadIdx.x; int kc=K>>4; long r=id/kc; int c=id%kc; float v[16]; for(int i=0;i<16;i++)v[i]=0; bool ok=r<M; if(ok){ const int4* p=(const int4*)(x+id*8); un4(p[0],v); un4(p[1],v+8); }
  float mx=0; for(int i=0;i<16;i++)mx=fmaxf(mx,fabsf(v[i])); mx=fmaxf(mx,__shfl_xor_sync(~0u,mx,1)); mx=fmaxf(mx,__shfl_xor_sync(~0u,mx,2)); if(!ok) return; float is=mx>0?127.f/mx:0.f; u32* d=tw(y,r,c*4,K); for(int i=0;i<4;i++) d[i*4]=q4(v+4*i,is); if(!(c&3)) *ts(s,r,c>>2,K/64)=mx/127.f;
}
// causal depthwise conv over time + silu, then l2 norm for q and k. A warp walks one head through 64 steps and keeps the last three rows in registers
template<int W> DF void gdnpre_(const u32* __restrict__ m,const float* __restrict__ c,u32* __restrict__ q,u32* __restrict__ k,u32* __restrict__ v){
  int hs=blockIdx.y*(blockDim.x>>5)+(threadIdx.x>>5),t=threadIdx.x&31,ch=hs*128+t*4,t0=blockIdx.x*64,kind=hs>>4; float4 w[4]; for(int i=0;i<4;i++) w[i]=((const float4*)c)[ch+i]; uint2 p[19]; const u32* mp=m+(long)t0*(W/2)+ch/2;
  for(int j=0;j<3;j++) p[j]=t0>0?*(const uint2*)(mp+(long)(j-3)*(W/2)):make_uint2(0,0);
  u32* o=(kind==0?q:kind==1?k:v)+((long)(hs&15)*128+t*4)/2+(long)t0*1024;
  for(int s=0;s<64;s+=16){ for(int j=0;j<16;j++) p[3+j]=*(const uint2*)(mp+(long)(s+j)*(W/2));
    for(int j=0;j<16;j++){ float y[4],a=0; y[0]=silu(lo(p[j].x)*w[0].x+lo(p[j+1].x)*w[0].y+lo(p[j+2].x)*w[0].z+lo(p[j+3].x)*w[0].w); y[1]=silu(hi(p[j].x)*w[1].x+hi(p[j+1].x)*w[1].y+hi(p[j+2].x)*w[1].z+hi(p[j+3].x)*w[1].w); y[2]=silu(lo(p[j].y)*w[2].x+lo(p[j+1].y)*w[2].y+lo(p[j+2].y)*w[2].z+lo(p[j+3].y)*w[2].w); y[3]=silu(hi(p[j].y)*w[3].x+hi(p[j+1].y)*w[3].y+hi(p[j+2].y)*w[3].z+hi(p[j+3].y)*w[3].w);
      if(kind<2){ for(int i=0;i<4;i++) a+=y[i]*y[i]; a=rsqrtf(wsum(a)+1e-6f); for(int i=0;i<4;i++)y[i]*=a; } *(uint2*)(o+(long)(s+j)*1024)=make_uint2(B2(y[0],y[1]),B2(y[2],y[3])); }
    for(int j=0;j<3;j++) p[j]=p[16+j]; }
}
GK gdnpre2(const u32* m,const float* c,u32* q,u32* k,u32* v){ gdnpre_<6144>(m,c,q,k,v); }
// rms norm per head, times silu(z) -> int8 tiles
GK gdnpost2(const u32* __restrict__ o,const u32* __restrict__ z,const float* __restrict__ w,u8* __restrict__ y,float* __restrict__ s,int M){
  int id=blockIdx.x*(blockDim.x>>5)+(threadIdx.x>>5),t=threadIdx.x&31,r=id>>4,h=id&15; if(r>=M) return; uint2 p=*(const uint2*)(o+((long)id*128+t*4)/2),g=*(const uint2*)(z+((long)r*2048+h*128+t*4)/2); float v[4]={lo(p.x),hi(p.x),lo(p.y),hi(p.y)},u[4]={lo(g.x),hi(g.x),lo(g.y),hi(g.y)},a=0; for(int i=0;i<4;i++)a+=v[i]*v[i];
  float k=rsqrtf(wsum(a)/128.f+1e-6f),mx=0; for(int i=0;i<4;i++){ v[i]*=k*w[t*4+i]*silu(u[i]); mx=fmaxf(mx,fabsf(v[i])); } for(int i=1;i<16;i<<=1) mx=fmaxf(mx,__shfl_xor_sync(~0u,mx,i));
  float is=mx>0?127.f/mx:0.f; *tw(y,r,h*32+t,2048)=q4(v,is); if(!(t&15)) *ts(s,r,h*2+(t>>4),32)=mx/127.f;
}
// q,k rms norm and rotary on the first 64 of 256 dims. in: [T,5120] = 8x(q256,gate256), k 2x256, v 2x256
GK attnpre2(const u32* __restrict__ m,const float* __restrict__ qn,const float* __restrict__ kn,const float* __restrict__ cs,u32* __restrict__ q,u32* __restrict__ k,int M){
  int id=blockIdx.x*(blockDim.x>>5)+(threadIdx.x>>5),t=threadIdx.x&31,r=id/10,h=id%10; if(r>=M) return; float v[8],a=0; un4(*(const int4*)(m+((long)r*5120+(h<8?h*512:4096+(h-8)*256)+t*8)/2),v); for(int i=0;i<8;i++)a+=v[i]*v[i];
  a=rsqrtf(wsum(a)/256.f+1e-6f); const float* w=(h<8?qn:kn)+t*8; for(int i=0;i<8;i++) v[i]*=a*(1.f+w[i]); float u[8]; for(int i=0;i<8;i++) u[i]=__shfl_xor_sync(~0u,v[i],4);
  if(t<8) for(int i=0;i<8;i++){ int j=(t&3)*8+i; float c=cs[(long)r*64+j],n=cs[(long)r*64+32+j]; v[i]=t<4?v[i]*c-u[i]*n:v[i]*c+u[i]*n; }
  *(int4*)((h<8?q+((long)r*8+h)*128:k+((long)r*2+h-8)*128)+t*4)=pk4(v);
}
// model file codes -> packed records. 64-row blocks go to block (i*mul+off), which interleaves gate and up
GK pack(const u8* __restrict__ in,const u8* __restrict__ c,u32* __restrict__ nib,u32* __restrict__ ext,unsigned short* __restrict__ sc,float ds,int N,int K,int mul,int off,int b){
  long id=(long)blockIdx.x*blockDim.x+threadIdx.x; int G=K>>6; long n8=id/(G*32); if(n8>=N/8) return; int g=(id>>5)%G,t=id&31,n=n8*8+(t>>2),hb=1<<(b-1); long d=((n8>>3)*mul+off)*8+(n8&7),d32=d>>2; int j=d&3; u32 w[2][4];
  // thread t of a matrix op holds outputs t/4 .. : its B words cover output 2*(t&3).. see below
  for(int p=0;p<2;p++)for(int q=0;q<4;q++){ w[p][q]=0; int gg=p?(g^1):g; for(int i=0;i<4;i++){ long a=(long)n*K+gg*64+q*16+(t&3)*4+i; int v=b>4?in[a]:(in[a>>1]>>((a&1)*4))&15; w[p][q]|=((u32)((v-hb)<<(8-b))&255u)<<(8*i); } }
  u32* v=w[0]; u32* o=nib+((d32*G+g)*32+t)*8+j*2; 
  if(b==4){ o[0]=v[0]|(v[2]>>4&0x0f0f0f0fu); o[1]=v[1]|(v[3]>>4&0x0f0f0f0fu); }
  if(b==5){ o[0]=v[0]|(v[2]>>5&0x07070707u); o[1]=v[1]|(v[3]>>5&0x07070707u); if(!(g&1)) ext[((d32*(G>>1)+(g>>1))*32+t)*4+j]=(v[2]>>3&0x03030303u)|((v[3]>>3&0x03030303u)<<2)|((w[1][2]>>3&0x03030303u)<<4)|((w[1][3]>>3&0x03030303u)<<6); }
  if(b==6){ o[0]=v[0]|(v[3]>>6&0x03030303u); o[1]=v[1]|(v[3]>>4&0x03030303u); ext[((d32*G+g)*32+t)*4+j]=v[2]|(v[3]>>2&0x03030303u); }
  if(t<8){ u32 z=c[(n8*8+t)*G+g]; float f=exp2f(8.f-(z&127)*.125f+ds); if(z&128)f=-f; unsigned short h; asm("cvt.rn.f16.f32 %0, %1;":"=h"(h):"f"(f)); sc[((d32*G+g)*4+(t>>1))*8+j*2+(t&1)]=h; }
}
// resized pixels straight to int8 patch tiles: the value is an integer already, so nothing is lost. K=1536 = 3 colours x 2 times x 256
GK rsvq(const float* __restrict__ in,const int* __restrict__ lo_,const float* __restrict__ w,int K,int inH,int outH,int outW,int frame,int frames,u8* __restrict__ o){
  long id=(long)blockIdx.x*blockDim.x+threadIdx.x; if(id>=(long)outH*outW) return; int y=id/outW,x=id%outW,py=y/16,px=x/16; long patch=((long)(py/2)*(outW/32)+px/2)*4+(py&1)*2+(px&1);
  for(int c=0;c<3;c++){ float a=0; for(int j=0;j<K;j++){float f=w[y*K+j]; if(f!=0.f) a+=f*in[((long)c*inH+lo_[y]+j)*outW+x];} a=rintf(fminf(fmaxf(a,0.f),255.f)); for(int t=frame;t<frame+frames;t++) ((u8*)tw(o,patch,((c*2+t)*16+y%16)*4+x%16/4,1536))[x%4]=(u8)((int)a-128); }
}
GK gate2(const b16* __restrict__ ab,const float* __restrict__ Al,const float* __restrict__ dt,b16* __restrict__ beta,float* __restrict__ g,int n){
  int id=blockIdx.x*(blockDim.x>>5)+(threadIdx.x>>5),t=threadIdx.x&31,h=id&15,c=id>>4; if(c>=n) return; float e=-expf(Al[h])*1.4426950408889634f,d=dt[h],v[2]; long r=(long)c*64+t; b16 x[2]={ab[r*32+h],ab[(r+32)*32+h]},y[2]={ab[r*32+16+h],ab[(r+32)*32+16+h]};
  for(int i=0;i<2;i++){ beta[(r+i*32)*16+h]=B(1.f/(1.f+expf(-F(x[i])))); float a=F(y[i])+d; v[i]=e*(a>20.f?a:log1pf(expf(a))); }
  for(int i=1;i<32;i<<=1){ float a=__shfl_up_sync(~0u,v[0],i),b=__shfl_up_sync(~0u,v[1],i); if(t>=i){ v[0]+=a; v[1]+=b; } } float z=__shfl_sync(~0u,v[0],31); g[r*16+h]=v[0]; g[(r+32)*16+h]=v[1]+z;
}
// copy `words` words for every i < n0, j < n1, each with its own strides (in words)
GK mv(const u32* __restrict__ a,u32* __restrict__ o,int n0,int s0,int d0,int n1,int s1,int d1,int words){
  long id=(long)blockIdx.x*blockDim.x+threadIdx.x; if(id>=(long)n0*n1*words) return; int w=id%words; id/=words; long j=id%n1,i=id/n1; o[i*d0+j*d1+w]=a[i*s0+j*s1+w];
}
GK fillf(float* o,float v,int n){ int i=blockIdx.x*blockDim.x+threadIdx.x; if(i<n) o[i]=v; }
GK rsh(const u8* __restrict__ in,const int* __restrict__ lo,const float* __restrict__ w,int K,int inW,int rows,int outW,float* __restrict__ o,int ch){
  long id=(long)blockIdx.x*blockDim.x+threadIdx.x; if(id>=(long)rows*outW) return; int y=id/outW,x=id%outW; float a[3]={0,0,0}; const u8* p=in+((long)y*inW+lo[x])*ch; for(int j=0;j<K;j++){float f=w[x*K+j]; if(f==0.f) continue; for(int c=0;c<3;c++)a[c]+=f*p[j*ch+(ch==4?2-c:c)];} for(int c=0;c<3;c++) o[((long)c*rows+y)*outW+x]=a[c];
}
// rows ix[0..n) of a table, w x 16 bytes each
GK take(const int4* __restrict__ in,int4* __restrict__ o,const int* __restrict__ ix,int n,int w){ int i=blockIdx.x*blockDim.x+threadIdx.x; if(i<n*w) o[i]=in[(long)ix[i/w]*w+i%w]; }
GK addf(b16* __restrict__ x,const float* __restrict__ p,long n){ long i=(long)blockIdx.x*blockDim.x+threadIdx.x; if(i<n) x[i]=B(F(x[i])+p[i]); }
template<int N> DF float ssum(float* s){ float a=0; for(int i=0;i<N;i++) a+=s[i]; return a; }
GK proj(const b16* __restrict__ x,const float* __restrict__ W,const float* __restrict__ bi,float* __restrict__ y,int K){
  __shared__ float s[256]; __shared__ float v[1024]; long r=(long)blockIdx.x*1024; int t=threadIdx.x; float a=0; for(int i=t;i<1024;i+=256){v[i]=F(x[r+i]);a+=v[i];} s[t]=a; __syncthreads(); float m=ssum<256>(s)/1024.f; __syncthreads();
  a=0; for(int i=t;i<1024;i+=256){v[i]-=m;a+=v[i]*v[i];} s[t]=a; __syncthreads(); float k=rsqrtf(ssum<256>(s)/1024.f+1e-5f); a=0; const float* w=W+(long)t*K; for(int i=0;i<1024;i++) a+=w[i]*v[i]; y[(long)blockIdx.x*256+t]=a*k+bi[t];
}
// ---- integer attention for the vision tower: 12 heads of 64 ----
// vispre3: [V,2304] bf16 q,k,v -> int8. Q in input tiles (one scale per row and head), K and V in records of 32 keys, thread-major:
//   KT[h][V/32][32][4 blocks of 8 keys][2 x 32 dims][2] u32, VT[h][V/32][32][8 blocks of 8 dims][2] u32 with the keys in the order the softmax fragment has them
//   KS[h][V/32][4][8 pairs] half: key scales, then value scales
DF u32 h2(float a,float b){ unsigned short x,y; asm("cvt.rn.f16.f32 %0, %1;":"=h"(x):"f"(a)); asm("cvt.rn.f16.f32 %0, %1;":"=h"(y):"f"(b)); return (u32)x|((u32)y<<16); }
GK vispre3(const u32* __restrict__ m,const float* __restrict__ cs,u8* __restrict__ Q,float* __restrict__ QS,u32* __restrict__ KT,u8* __restrict__ VT,unsigned short* __restrict__ KS,int V1,int Va,int V2){
  WARP(Va+(V2+63)/64*64) int V=V1; if(r>=Va){ V=V2; r-=Va; m+=(long)Va*1152; cs+=(long)Va*64; Q+=(long)Va*768; QS+=(long)Va*12; KT+=(long)Va*192; VT+=(long)Va*768; KS+=(long)Va*24; } else if(r>=(V1+63)/64*64) return; int V32=(V+63)/64*2,t2=t&15; bool ok=r<V;
  float c0=0,c1=0,n0=0,n1=0; if(ok){ c0=cs[(long)r*64+t2*2];c1=cs[(long)r*64+t2*2+1];n0=cs[(long)r*64+32+t2*2];n1=cs[(long)r*64+33+t2*2]; } if(t<16){n0=-n0;n1=-n1;}
  for(int h=0;h<12;h++){ float v[3][2],mx[3];
    for(int e=0;e<3;e++){ u32 p=ok?m[(long)r*1152+(e*12+h)*32+t]:0; float a=lo(p),b=hi(p); if(e<2){ u32 o=__shfl_xor_sync(~0u,p,16); float a2=a*c0+lo(o)*n0,b2=b*c1+hi(o)*n1; a=a2;b=b2; } v[e][0]=a; v[e][1]=b; float x=fmaxf(fabsf(a),fabsf(b)); for(int i=1;i<32;i<<=1) x=fmaxf(x,__shfl_xor_sync(~0u,x,i)); mx[e]=x; }
    float is[3]; for(int e=0;e<3;e++) is[e]=mx[e]>0?127.f/mx[e]:0.f; int i8[3][2]; for(int e=0;e<3;e++)for(int i=0;i<2;i++) i8[e][i]=__float2int_rn(v[e][i]*is[e])&255;
    u32 q=i8[0][0]|(i8[0][1]<<8),k=i8[1][0]|(i8[1][1]<<8); q=(t&1)?__shfl_xor_sync(~0u,q,1)|(q<<16):q|(__shfl_xor_sync(~0u,q,1)<<16); k=(t&1)?__shfl_xor_sync(~0u,k,1)|(k<<16):k|(__shfl_xor_sync(~0u,k,1)<<16);
    long rec=(long)h*V32+(r>>5); int c=(r&7)>>1,nb=(r>>3)&3;
    if(!(t&1)){ int d4=t>>1; if(ok) *tw(Q,r,h*16+d4,768)=q; KT[rec*512+((r&7)*4+(d4&3))*16+nb*4+(d4>>3)*2+((d4>>2)&1)]=k; }
    for(int i=0;i<2;i++){ int d=t*2+i; VT[rec*2048+((d&7)*4+c)*64+((d>>3)*2+(nb>>1))*4+(r&1)+2*(nb&1)]=(u8)i8[2][i]; }
    if(t==0){ if(ok) QS[(long)h*V32*32+r]=mx[0]/127.f; unsigned short* z=KS+(rec*4+c)*16; z[nb*2+(r&1)]=(unsigned short)h2(mx[1]/127.f,0); z[8+nb*2+(r&1)]=(unsigned short)h2(mx[2]/127.f,0); }
  }
}
DF void mmau(int* c,const u32* a,u32 b0,u32 b1){ asm volatile("mma.sync.aligned.m16n8k32.row.col.s32.u8.s8.s32 {%0,%1,%2,%3},{%4,%5,%6,%7},{%8,%9},{%0,%1,%2,%3};":"+r"(c[0]),"+r"(c[1]),"+r"(c[2]),"+r"(c[3]):"r"(a[0]),"r"(a[1]),"r"(a[2]),"r"(a[3]),"r"(b0),"r"(b1)); }
// one warp: 16 queries of one head against all keys. Softmax weights stay float32 (no running maximum: a bound on the score keeps them in range) and are rounded to uint8 per row and 64 keys, times the value scale of each key.
GK vat8(const u8* __restrict__ Q,const float* __restrict__ QS,const u32* __restrict__ KT,const u32* __restrict__ VT,const u32* __restrict__ KS,u8* __restrict__ Y,float* __restrict__ YS,int V1,int Va,int V2){
  int id=blockIdx.x*(blockDim.x>>5)+(threadIdx.x>>5),t=threadIdx.x&31,c=t&3,V=V1; { int n1=(V1+15)/16*12; if(id>=n1){ id-=n1; V=V2; Q+=(long)Va*768; QS+=(long)Va*12; KT+=(long)Va*192; VT+=(long)Va*192; KS+=(long)Va*12; Y+=(long)Va*768; YS+=(long)Va*12; } } int R=(V+15)/16,C=(V+63)/64,h=id/R,r0=(id%R)*16; if(h>=12) return;
  int4 a0=ldg4(Q+(long)r0*768+h*1024+t*16),a1=ldg4(Q+(long)r0*768+h*1024+512+t*16); const int4 mg=make_int4(0x4B400000,0x4B400000,0x4B400000,0x4B400000);
  float qs[2]; for(int i=0;i<2;i++){ int rr=r0+i*8+(t>>2); qs[i]=rr<V?QS[(long)h*C*64+rr]*(.125f*1.4426950408889634f):0.f; }
  float l[2]={0,0},acc[8][4]; for(int j=0;j<8;j++)for(int k=0;k<4;k++)acc[j][k]=0;
  const u32* kt=KT+((long)h*C*2*32+t)*16,*vt=VT+((long)h*C*2*32+t)*16,*ks=KS+((long)h*C*2*4+c)*8;
  for(int g=0;g<C;g++){ float p[2][16],mx[2]={0,0}; 
    for(int f=0;f<2;f++){ int4 b0=ldg4(kt+(g*2+f)*512),b1=ldg4(kt+(g*2+f)*512+4),b2=ldg4(kt+(g*2+f)*512+8),b3=ldg4(kt+(g*2+f)*512+12),s0=ldg4(ks+(g*2+f)*32),s1=ldg4(ks+(g*2+f)*32+4); int s[4][4];
      mmai(s[0],a0,b0.x,b0.y,mg); mmai(s[1],a0,b1.x,b1.y,mg); mmai(s[2],a0,b2.x,b2.y,mg); mmai(s[3],a0,b3.x,b3.y,mg); mmac(s[0],a1,b0.z,b0.w); mmac(s[1],a1,b1.z,b1.w); mmac(s[2],a1,b2.z,b2.w); mmac(s[3],a1,b3.z,b3.w);
      u32 sk[4]={(u32)s0.x,(u32)s0.y,(u32)s0.z,(u32)s0.w},sv[4]={(u32)s1.x,(u32)s1.y,(u32)s1.z,(u32)s1.w};
      for(int j=0;j<4;j++)for(int e=0;e<2;e++){ float k=h2f(e?sk[j]>>16:sk[j]&0xffff),w=h2f(e?sv[j]>>16:sv[j]&0xffff),z=-12582912.f*k; bool on=g*64+f*32+j*8+c*2+e<V; for(int i=0;i<2;i++){ float x=exp2f(fminf(__fmaf_rn(__int_as_float(s[j][i*2+e]),k,z)*qs[i],112.f)); if(!on) x=0.f; l[i]+=x; x*=w; p[i][f*8+j*2+e]=x; mx[i]=fmaxf(mx[i],x); } } }
    u32 P[2][4]; float ps[2]; for(int i=0;i<2;i++){ float x=mx[i]; x=fmaxf(x,__shfl_xor_sync(~0u,x,1)); x=fmaxf(x,__shfl_xor_sync(~0u,x,2)); float is=x>0?255.f/x:0.f; ps[i]=x*(1.f/255.f); for(int w=0;w<4;w++){ u32 q=0; for(int e=0;e<4;e++) q|=(__float_as_uint(__fmaf_rn(p[i][w*4+e],is,12582912.f))&255u)<<(8*e); P[i][w]=q; } }
    int o[8][4]; for(int j=0;j<8;j++)for(int k=0;k<4;k++)o[j][k]=0x4B400000;
    for(int f=0;f<2;f++){ u32 A[4]={P[0][f*2],P[1][f*2],P[0][f*2+1],P[1][f*2+1]}; for(int j=0;j<4;j++){ int4 b=ldg4(vt+(g*2+f)*512+j*4); mmau(o[j*2],A,b.x,b.y); mmau(o[j*2+1],A,b.z,b.w); } }
    for(int i=0;i<2;i++){ float z=-12582912.f*ps[i]; for(int j=0;j<8;j++)for(int e=0;e<2;e++) acc[j][i*2+e]+=__fmaf_rn(__int_as_float(o[j][i*2+e]),ps[i],z); }
  }
  // straight to the int8 input of the output projection: a head is exactly one scale group of 64 columns
  for(int i=0;i<2;i++){ int rr=r0+i*8+(t>>2); float k=l[i],mx=0; k+=__shfl_xor_sync(~0u,k,1); k+=__shfl_xor_sync(~0u,k,2); k=1.f/k; for(int j=0;j<8;j++)for(int e=0;e<2;e++) mx=fmaxf(mx,fabsf(acc[j][i*2+e])); mx=fmaxf(mx,__shfl_xor_sync(~0u,mx,1)); mx=fmaxf(mx,__shfl_xor_sync(~0u,mx,2)); if(rr>=V) continue; float is=mx>0?127.f/mx:0.f;
    for(int j=0;j<8;j++){ int d=j*8+c*2; unsigned short* w=(unsigned short*)tw(Y,rr,h*16+d/4,768)+((d>>1)&1); *w=(unsigned short)((__float2int_rn(acc[j][i*2]*is)&255)|((__float2int_rn(acc[j][i*2+1]*is)&255)<<8)); } if(!c) *ts(YS,rr,h,12)=mx*k/127.f; }
}

// ---- pointer keys: the state of the picture tower, normalised as the tower does and once more without weights -> int8 tiles ----
GK lnq2(const u32* __restrict__ x,const float* __restrict__ w,const float* __restrict__ bi,u8* __restrict__ y,float* __restrict__ s,int M){
  WARP(M) const int4* p=(const int4*)(x+(long)r*384)+t; float v[3][8]; for(int k=0;k<3;k++) un4(p[k*32],v[k]);
  for(int e=0;e<2;e++){ float a=0; for(int k=0;k<3;k++) for(int i=0;i<8;i++) a+=v[k][i]; float m=wsum(a)/768.f; a=0; for(int k=0;k<3;k++) for(int i=0;i<8;i++){ v[k][i]-=m; a+=v[k][i]*v[k][i]; } float q=rsqrtf(wsum(a)/768.f+1e-6f);
    for(int k=0;k<3;k++) for(int i=0;i<8;i++){ v[k][i]*=q; if(!e) v[k][i]=v[k][i]*w[k*256+t*8+i]+bi[k*256+t*8+i]; } }
  for(int k=0;k<3;k++) put8(y,s,r,k*32+t,768,v[k]);
}
// layer norm of a 1024 row without weights -> int8 tiles
GK lnk(const u32* __restrict__ x,u8* __restrict__ y,float* __restrict__ s,int M){
  WARP(M) const int4* p=(const int4*)(x+(long)r*512)+t; float v[4][8],a=0; for(int k=0;k<4;k++){ un4(p[k*32],v[k]); for(int i=0;i<8;i++) a+=v[k][i]; } float m=wsum(a)/1024.f; a=0; for(int k=0;k<4;k++) for(int i=0;i<8;i++){ v[k][i]-=m; a+=v[k][i]*v[k][i]; } float q=rsqrtf(wsum(a)/1024.f+1e-5f);
  for(int k=0;k<4;k++){ for(int i=0;i<8;i++) v[k][i]*=q; put8(y,s,r,k*32+t,1024,v[k]); }
}
// how alike every cell and every query are: cosine times the scale that is already in the query. K bf16 [M,256], q [B,256] -> [B,M]
GK alike(const u32* __restrict__ K,const float* __restrict__ q,float* __restrict__ o,int M,int B){
  WARP(M) float v[8],a=0; un4(*(const int4*)(K+(long)r*128+t*4),v); for(int i=0;i<8;i++) a+=v[i]*v[i]; a=rsqrtf(wsum(a)+1e-12f);
  for(int b=0;b<B;b++){ float s=0; for(int i=0;i<8;i++) s+=v[i]*q[b*256+t*8+i]; s=wsum(s)*a; if(!t) o[(long)b*M+r]=s; }
}
// ---- the pointer head for questions, on the GPU: from the last row of every question to its best cells, their chances and their boxes ----
// layer norm without weights of the last row of every question: x bf16 [R][1024], rows [B] -> f32 [B][1024]
GK hrow(const u32* __restrict__ x,const int* __restrict__ rows,float* __restrict__ y,int B){
  WARP(B) const int4* p=(const int4*)(x+(long)rows[r]*512)+t; float v[4][8],a=0; for(int k=0;k<4;k++){ un4(p[k*32],v[k]); for(int i=0;i<8;i++) a+=v[k][i]; } float m=wsum(a)/1024.f; a=0; for(int k=0;k<4;k++) for(int i=0;i<8;i++){ v[k][i]-=m; a+=v[k][i]*v[k][i]; } float q=rsqrtf(wsum(a)/1024.f+1e-5f);
  for(int k=0;k<4;k++) for(int i=0;i<8;i++) y[(long)r*1024+k*256+t*8+i]=v[k][i]*q;
}
// y = act(W x + bias) for B inputs, one warp per output. act 0 none, 1 gelu, 2 tanh, 3 tanh times row b / per of mul
GK hlin(const float* __restrict__ W,const float* __restrict__ bias,const float* __restrict__ x,float* __restrict__ y,int O,int I,int B,int act,const float* __restrict__ mul,int per){
  WARP(O) const float* w=W+(long)r*I;
  for(int b=0;b<B;b++){ const float* xb=x+(long)b*I; float s=0; for(int i=t*4;i<I;i+=128){ float4 a=*(const float4*)(w+i),c=*(const float4*)(xb+i); s+=a.x*c.x+a.y*c.y+a.z*c.z+a.w*c.w; } s=wsum(s)+bias[r];
    if(act==1) s=gelue(s); else if(act>=2) s=tanhf(s); if(act==3) s*=mul[(long)(b/per)*O+r]; if(!t) y[(long)b*O+r]=s; }
}
// queries of 256 numbers scaled to length sc
GK hq(const float* __restrict__ k,float* __restrict__ q,float sc,int B){ WARP(B) float v[8],a=0; for(int i=0;i<8;i++){ v[i]=k[r*256+t*8+i]; a+=v[i]*v[i]; } a=sc*rsqrtf(fmaxf(wsum(a),1e-24f)); for(int i=0;i<8;i++) q[r*256+t*8+i]=v[i]*a; }
// one block of 256 per question: softmax over the M cells and "not here" (null times 4), then the 24 best cells, best first. out [B][49]: chance of "not here", 24 chances; sel [B][24]
GK hpick(const float* __restrict__ heat,const float* __restrict__ nul,float* __restrict__ out,int* __restrict__ sel,const int* __restrict__ dn){
  const int M=dn[1];
  __shared__ float red[8],cv[8*24]; __shared__ int ci[8*24]; int b=blockIdx.x,t=threadIdx.x,w=t>>5,l=t&31; const float* h=heat+(long)b*M; float nl=nul[b]*4.f;
  float mx=nl; for(int i=t;i<M;i+=256) mx=fmaxf(mx,h[i]); for(int o=16;o;o>>=1) mx=fmaxf(mx,__shfl_xor_sync(~0u,mx,o)); if(!l) red[w]=mx; __syncthreads(); mx=red[0]; for(int i=1;i<8;i++) mx=fmaxf(mx,red[i]); __syncthreads();
  float s=0; for(int i=t;i<M;i+=256) s+=expf(h[i]-mx); s=wsum(s); if(!l) red[w]=s; __syncthreads(); s=expf(nl-mx); for(int i=0;i<8;i++) s+=red[i];
  // every warp: the 24 best of its stripe, by turns of the warp's best; then the first warp: the 24 best of those
  int n=min(24,M); float last=3e38f; int li=-1;
  for(int k=0;k<n;k++){ float bv=-3e38f; int bi=0x7fffffff; for(int i=w*32+l;i<M;i+=256){ float v=h[i]; if((v<last||v==last&&i>li)&&(v>bv||v==bv&&i<bi)){ bv=v; bi=i; } }
    for(int o=16;o;o>>=1){ float ov=__shfl_xor_sync(~0u,bv,o); int oi=__shfl_xor_sync(~0u,bi,o); if(ov>bv||ov==bv&&oi<bi){ bv=ov; bi=oi; } } if(!l){ cv[w*24+k]=bv; ci[w*24+k]=bi; } last=bv; li=bi; }
  __syncthreads(); if(w) return; last=3e38f; li=-1;
  for(int k=0;k<n;k++){ float bv=-3e38f; int bi=0x7fffffff; for(int j=l;j<8*n;j+=32){ int w2=j/n,k2=j%n; float v=cv[w2*24+k2]; int i=ci[w2*24+k2]; if(i==0x7fffffff) continue; if((v<last||v==last&&i>li)&&(v>bv||v==bv&&i<bi)){ bv=v; bi=i; } }
    for(int o=16;o;o>>=1){ float ov=__shfl_xor_sync(~0u,bv,o); int oi=__shfl_xor_sync(~0u,bi,o); if(ov>bv||ov==bv&&oi<bi){ bv=ov; bi=oi; } } if(!l){ sel[b*24+k]=bi; out[b*49+1+k]=expf(bv-mx)/s; } last=bv; li=bi; }
  if(!l) out[b*49]=expf(nl-mx)/s;
}
// `alike` with the number of cells on the GPU
GK alike2(const u32* __restrict__ K,const float* __restrict__ q,float* __restrict__ o,const int* __restrict__ dn,int B){
  const int M=dn[1]; WARP(M) float v[8],a=0; un4(*(const int4*)(K+(long)r*128+t*4),v); for(int i=0;i<8;i++) a+=v[i]*v[i]; a=rsqrtf(wsum(a)+1e-12f);
  for(int b=0;b<B;b++){ float s=0; for(int i=0;i<8;i++) s+=v[i]*q[b*256+t*8+i]; s=wsum(s)*a; if(!t) o[(long)b*M+r]=s; }
}
// keys of the chosen cells as f32: K bf16 [M][256], sel [n] -> x [n][256]
GK hgather(const u32* __restrict__ K,const int* __restrict__ sel,float* __restrict__ x,int n){ WARP(n) float v[8]; un4(*((const int4*)(K+(long)sel[r]*128)+t),v); for(int i=0;i<8;i++) x[(long)r*256+t*8+i]=v[i]; }
// ---- questions: B of them with T rows each (T <= 64), side by side, all starting from what the screen left behind ----
// what an attention layer keeps of the screen: keys in groups of 8 rows, KT[2][N/8][256][8], and values V[2][N][256], both bf16
GK keep(const b16* __restrict__ k,const u32* __restrict__ m,b16* __restrict__ KT,u32* __restrict__ V,int N){
  long id=(long)blockIdx.x*blockDim.x+threadIdx.x; int N8=(N+7)/8*8; if(id>=(long)N8*512) return; int h=id/((long)N8*256),d=id%256; long r=id/256%N8; bool ok=r<N;
  KT[((h*(long)(N8/8)+(r>>3))*256+d)*8+(r&7)]=ok?k[(r*2+h)*256+d]:0; if(!(d&1)) V[(h*(long)N8+r)*128+(d>>1)]=ok?m[(r*5120+4608+h*256+d)>>1]:0;
}
// attention of a question: 8 rows of one head against the whole screen and the earlier rows of the question itself. Scores are bounded, so the softmax needs no running maximum.
// qb [R,8,256], kb [R,2,256], m [R,5120] = 8 x (query, gate), keys, values. One block: two warps
GK askat(const b16* __restrict__ qb,const b16* __restrict__ kb,const b16* __restrict__ m,const b16* __restrict__ KT,const b16* __restrict__ V,u32* __restrict__ out,int N,int B,int T){
  __shared__ __align__(16) float q[256][8],p[512][8],l[64][8]; int G=(T+7)/8,id=blockIdx.x,h=id%8,g=id/8%G,b=id/8/G,kh=h>>2,t=threadIdx.x,wp=t>>5,c=t&31; if(b>=B) return; int N8=(N+7)/8*8; long r0=(long)b*T+g*8;
  for(int i=t;i<2048;i+=64){ int e=i&7,d=i>>3; q[d][e]=g*8+e<T?F(qb[((r0+e)*8+h)*256+d])*(.0625f*1.4426950408889634f):0.f; } __syncthreads();
  float L[8],A[8][8]; for(int i=0;i<8;i++){ L[i]=0; for(int j=0;j<8;j++) A[i][j]=0; }
  for(int n0=0;n0<N8+64;n0+=512){ // the last piece is the question itself
    bool own=n0>=N8; if(own) n0=N8; int n=own?T:min(512,N8-n0);
    if(!own){ int k0=n0+t*8; if(k0<N8){ float s[8][8]; for(int i=0;i<8;i++)for(int j=0;j<8;j++)s[i][j]=0; const int4* kp=(const int4*)(KT+(kh*(long)N8+k0)*256);
        for(int d=0;d<256;d++){ float k[8]; un4(kp[d],k); float4 a=*(const float4*)&q[d][0],e=*(const float4*)&q[d][4]; float z[8]={a.x,a.y,a.z,a.w,e.x,e.y,e.z,e.w}; for(int i=0;i<8;i++)for(int j=0;j<8;j++) s[i][j]+=z[i]*k[j]; }
        for(int j=0;j<8;j++){ bool on=k0+j<N; for(int i=0;i<8;i++){ float x=on?exp2f(fminf(s[i][j],112.f)):0.f; L[i]+=x; p[t*8+j][i]=x; } } } }
    else if(t<T){ float s[8]; for(int i=0;i<8;i++)s[i]=0; const b16* kp=kb+(((long)b*T+t)*2+kh)*256; for(int d=0;d<256;d++){ float k=F(kp[d]); for(int i=0;i<8;i++) s[i]+=q[d][i]*k; } for(int i=0;i<8;i++){ float x=t<=g*8+i?exp2f(fminf(s[i],112.f)):0.f; L[i]+=x; p[t][i]=x; } }
    __syncthreads(); int hf=own?32:256;
    for(int k=wp*hf;k<min(n,(wp+1)*hf);k++){ const b16* vp=own?m+((long)b*T+k)*5120+4608+kh*256:V+(kh*(long)N8+n0+k)*256; float v[8]; un4(*((const int4*)vp+c),v); float4 a=*(const float4*)&p[k][0],e=*(const float4*)&p[k][4]; float z[8]={a.x,a.y,a.z,a.w,e.x,e.y,e.z,e.w}; for(int i=0;i<8;i++)for(int j=0;j<8;j++) A[i][j]+=z[i]*v[j]; }
    __syncthreads(); if(own) break; if(n0+512>=N8) n0=N8-512; }
  for(int i=0;i<8;i++) l[t][i]=L[i]; if(wp) for(int i=0;i<8;i++)for(int j=0;j<8;j++) p[i*32+c][j]=A[i][j]; __syncthreads(); if(wp) return;
  for(int i=0;i<8;i++){ float s=0; for(int k=c;k<64;k+=32) s+=l[k][i]; s=1.f/wsum(s); if(g*8+i>=T) continue; long r=r0+i; float a[8],z[8]; un4(*((const int4*)(m+r*5120+h*512+256)+c),z); for(int j=0;j<8;j++) a[j]=(A[i][j]+p[i*32+c][j])*s/(1.f+expf(-z[j])); *((int4*)(out+(r*8+h)*128)+c)=pk4(a); }
}
// The same attention in pieces, so that the whole GPU works on it: a block takes one head of one question against one stretch of the screen's keys (piece c < C),
// or against the question's own earlier rows (piece C). It leaves the sums of e^score and of e^score * value; askf adds the pieces up. No running maximum is needed, so pieces simply add.
// O [R][8][C+1][256], then L [R][8][C+1]. Shared: keys or values of 64 rows (u32 [64][129]), the queries (u32 [T][128]), e^score (float [T][64])
GK askp(const b16* __restrict__ qb,const b16* __restrict__ kb,const b16* __restrict__ m,const b16* __restrict__ KT,const b16* __restrict__ V,float* __restrict__ O,const int* __restrict__ dn,int B,int T,int C){
  const int N=dn[0];  // rows of the screen: on the GPU, so that one recording of these launches serves every screen
  extern __shared__ __align__(16) u32 sh[]; u32* kv=sh; u32* qs=sh+64*129; float* p=(float*)(qs+T*128);
  int c=blockIdx.x%(C+1),h=blockIdx.x/(C+1)%8,b=blockIdx.x/(C+1)/8,kh=h>>2,t=threadIdx.x,w=t>>5,l=t&31; if(b>=B) return;
  int N8=(N+7)/8*8,R=B*T; long r0=(long)b*T; bool own=c==C; int per=((N8+63)/64+C-1)/C*64,k0=own?0:c*per,k1=own?T:min(N8,k0+per); if(k0>=k1) return;  // askf leaves out pieces past the screen
  for(int i=t;i<T*128;i+=256) qs[i]=((const u32*)qb)[((r0+i/128)*8+h)*128+i%128];
  float acc[8][8],L[8]; for(int i=0;i<8;i++){ L[i]=0; for(int j=0;j<8;j++) acc[i][j]=0; }
  const float sc=.0625f*1.4426950408889634f;
  for(int s0=k0;s0<k1;s0+=64){ int n=min(64,k1-s0);
    __syncthreads();
    if(own){ for(int i=t;i<n*128;i+=256){ int k=i>>7,d=i&127; kv[k*129+d]=((const u32*)kb)[((r0+k)*2+kh)*128+d]; } }
    else for(int i=t;i<n*32;i+=256){ int g=i>>8,d=i&255; int4 v=ldg4(KT+((kh*(long)(N8/8)+(s0>>3)+g)*256+d)*8); const b16* e=(const b16*)&v; for(int j=0;j<8;j++) ((b16*)(kv+(g*8+j)*129))[d]=e[j]; }
    __syncthreads();
    for(int i=0;i<8;i++){ int r=w+i*8; if(r<T){ const u32* q=qs+r*128,*ka=kv+l*129,*kb2=kv+(l+32)*129; float a=0,e=0;
      for(int d=0;d<128;d++){ u32 x=q[d],y=ka[d],z=kb2[d]; a+=lo(x)*lo(y)+hi(x)*hi(y); e+=lo(x)*lo(z)+hi(x)*hi(z); }
      int u=s0+l,v=s0+l+32; bool on0=l<n&&(own?u<=r:u<N),on1=l+32<n&&(own?v<=r:v<N);
      float x0=on0?exp2f(fminf(a*sc,112.f)):0.f,x1=on1?exp2f(fminf(e*sc,112.f)):0.f; L[i]+=x0+x1; p[r*64+l]=x0; p[r*64+l+32]=x1; } }
    __syncthreads();
    if(own){ for(int i=t;i<n*128;i+=256){ int k=i>>7,d=i&127; kv[k*128+d]=((const u32*)m)[((r0+k)*5120+4608+kh*256)/2+d]; } }
    else for(int i=t;i<n*32;i+=256){ int k=i>>5,d=i&31; ((int4*)kv)[k*32+d]=ldg4(V+(kh*(long)N8+s0+k)*256+d*8); }
    __syncthreads();
    for(int k=0;k<n;k++){ float v[8]; un4(*((const int4*)kv+k*32+l),v); for(int i=0;i<8;i++){ int r=w+i*8; if(r<T){ float pk=p[r*64+k]; for(int j=0;j<8;j++) acc[i][j]+=pk*v[j]; } } }
  }
  for(int i=0;i<8;i++){ int r=w+i*8; float s=wsum(L[i]); if(r>=T) continue; long o=((r0+r)*8+h)*(C+1)+c; float4* d=(float4*)(O+o*256+l*8); d[0]=make_float4(acc[i][0],acc[i][1],acc[i][2],acc[i][3]); d[1]=make_float4(acc[i][4],acc[i][5],acc[i][6],acc[i][7]); if(!l) O[(long)R*8*(C+1)*256+o]=s; }
}
// the pieces of askp added up, divided by the sum of e^score, times the gate: one warp per row and head
GK askf(const float* __restrict__ O,const b16* __restrict__ m,u32* __restrict__ out,int R,int C,const int* __restrict__ dn){
  WARP(R*8) int h=r&7; long row=r>>3; const float* o=O+(long)r*(C+1)*256+t*8,*Ls=O+(long)R*8*(C+1)*256+(long)r*(C+1);
  const int N8=(dn[0]+7)/8*8,per=((N8+63)/64+C-1)/C*64,U=(N8+per-1)/per;  // pieces that hold keys, and the question's own piece C
  float a[8]={0,0,0,0,0,0,0,0},s=0; for(int c=0;c<=C;c++){ if(c>=U&&c<C) continue; float4 x=*(const float4*)(o+c*256),y=*(const float4*)(o+c*256+4); a[0]+=x.x;a[1]+=x.y;a[2]+=x.z;a[3]+=x.w;a[4]+=y.x;a[5]+=y.y;a[6]+=y.z;a[7]+=y.w; }
  for(int c=t;c<=C;c+=32) if(c<U||c==C) s+=Ls[c]; s=1.f/wsum(s);
  float z[8]; un4(*((const int4*)(m+row*5120+h*512+256)+t),z); for(int j=0;j<8;j++) a[j]=a[j]*s/(1.f+expf(-z[j])); *((int4*)(out+(row*8+h)*128)+t)=pk4(a);
}
// recurrent layer of a question, one head per block: convolution (its first rows reach back into the last rows of the screen), then the delta rule from the state S the screen left.
// With c the running sum of the log gates: w_t = b_t (v_t - e^c_t k_t S) - sum_s<t U_ts w_s, o_t = e^c_t q_t S + sum_s<=t A_ts w_s. Every thread owns one column, so only three barriers.
GK askrec(const b16* __restrict__ m,const b16* __restrict__ tail,const float* __restrict__ cw,const b16* __restrict__ ab,const float* __restrict__ Al,const float* __restrict__ dt,const b16* __restrict__ S,float2* __restrict__ scr,b16* __restrict__ out,int NB,int T){
  extern __shared__ __align__(16) u32 sh[]; u32* qk=sh; float* w=(float*)sh,*U=(float*)sh+T*128,*A=U+T*T,*be=A+T*T,*cs=be+T,*qn=cs+T,*kn=qn+T,*g=kn+T;
  int h=blockIdx.x%16,b=blockIdx.x/16,j=threadIdx.x; if(b>=NB) return; long r0=(long)b*T;
  #define MV(kind,t) ((t)<0?F(tail[(long)((t)+3)*6144+(kind)*2048+h*128+j]):F(m[(r0+(t))*6144+(kind)*2048+h*128+j]))
  #define CONV(kind,t) silu(MV(kind,(t)-3)*cw[((kind)*2048+h*128+j)*4]+MV(kind,(t)-2)*cw[((kind)*2048+h*128+j)*4+1]+MV(kind,(t)-1)*cw[((kind)*2048+h*128+j)*4+2]+MV(kind,t)*cw[((kind)*2048+h*128+j)*4+3])
  for(int t=0;t<T;t++) qk[t*128+j]=B2(CONV(0,t),CONV(1,t));
  if(j<T){ be[j]=1.f/(1.f+expf(-F(ab[(r0+j)*32+h]))); float a=F(ab[(r0+j)*32+16+h])+dt[h]; g[j]=-expf(Al[h])*(a>20.f?a:log1pf(expf(a))); } __syncthreads();
  if(j<T){ float a=0,e=0,c=0; for(int i=0;i<128;i++){ u32 v=qk[j*128+i]; a+=lo(v)*lo(v); e+=hi(v)*hi(v); } qn[j]=rsqrtf(a+1e-6f)*.08838834764831845f; kn[j]=rsqrtf(e+1e-6f); for(int i=0;i<=j;i++) c+=g[i]; cs[j]=c; } __syncthreads();
  for(int i=j;i<T*T;i+=128){ int t=i/T,s=i%T; if(s>t) continue; float a=0,e=0; for(int d=0;d<128;d++){ u32 v=qk[t*128+d]; float k=hi(qk[s*128+d]); a+=lo(v)*k; e+=hi(v)*k; } float f=expf(cs[t]-cs[s])*kn[s]; A[i]=a*f*qn[t]; U[i]=e*f*kn[t]*be[t]; }
  for(int t0=0;t0<T;t0+=8){ float a[8],e[8]; for(int i=0;i<8;i++) a[i]=e[i]=0; for(int d=0;d<128;d++){ float s=F(S[(h*128+d)*128+j]); for(int i=0;i<8;i++) if(t0+i<T){ u32 v=qk[(t0+i)*128+d]; a[i]+=lo(v)*s; e[i]+=hi(v)*s; } } for(int i=0;i<8;i++) if(t0+i<T){ float f=expf(cs[t0+i]); scr[((r0+t0+i)*16+h)*128+j]=make_float2(a[i]*f*qn[t0+i],e[i]*f*kn[t0+i]); } }
  __syncthreads();
  for(int t=0;t<T;t++){ float2 z=scr[((r0+t)*16+h)*128+j]; float x=be[t]*(CONV(2,t)-z.y),o=z.x; for(int s=0;s<t;s++){ float y=w[s*128+j]; x-=U[t*T+s]*y; o+=A[t*T+s]*y; } w[t*128+j]=x; out[((r0+t)*16+h)*128+j]=B(o+A[t*T+t]*x); }
}
// The same recurrent layer, with four blocks per head that each take 32 of its 128 value columns, so that more of the GPU works on it.
// Every block works out the convolved queries and keys and the T x T matrices itself; the state product and the solve are split by columns.
// Shared: qk u32 [T][129] (query, key), v / w float [T][32], A and U float [T][T], sa / se float [T][32], be, cs, qn, kn, g float [T], the block's columns of the state bf16 [128][32]
GK askrec2(const b16* __restrict__ m,const b16* __restrict__ tail,const float* __restrict__ cw,const b16* __restrict__ ab,const float* __restrict__ Al,const float* __restrict__ dt,const b16* __restrict__ S,b16* __restrict__ out,int NB,int T){
  extern __shared__ __align__(16) u32 sh[]; u32* qk=sh; float* vs=(float*)(qk+T*129),*A=vs+T*32,*U=A+T*T,*sa=U+T*T,*se=sa+T*32,*be=se+T*32,*cs=be+T,*qn=cs+T,*kn=qn+T,*g=kn+T; b16* sS=(b16*)(g+T);
  int sl=blockIdx.x&3,h=blockIdx.x>>2&15,b=blockIdx.x>>6,j=threadIdx.x,w=j>>5,c=j&31; if(b>=NB) return; long r0=(long)b*T;
  for(int i=j;i<512;i+=128) ((int4*)sS)[i]=ldg4(S+(long)h*16384+(i>>2)*128+sl*32+(i&3)*8);  // this block's 32 columns of the state, early: it takes a while
  if(j<T){ be[j]=1.f/(1.f+expf(-F(ab[(r0+j)*32+h]))); float a=F(ab[(r0+j)*32+16+h])+dt[h]; g[j]=-expf(Al[h])*(a>20.f?a:log1pf(expf(a))); }
  { // convolution along the rows, eight rows of loads in flight at a time; thread j: query and key column j, the first warp also value column j of the block
    const int cq=h*128+j,cv=h*128+sl*32+j; const bool hv=j<32; const float4 wq=*(const float4*)(cw+(long)cq*4),wk=*(const float4*)(cw+(long)(2048+cq)*4),wv=hv?*(const float4*)(cw+(long)(4096+cv)*4):make_float4(0,0,0,0);
    float q0=F(tail[cq]),q1=F(tail[6144+cq]),q2=F(tail[12288+cq]),k0=F(tail[2048+cq]),k1=F(tail[8192+cq]),k2=F(tail[14336+cq]),v0=0,v1=0,v2=0; if(hv){ v0=F(tail[4096+cv]); v1=F(tail[10240+cv]); v2=F(tail[16384+cv]); }
    for(int t0=0;t0<T;t0+=8){ float rq[8],rk[8],rv[8];
      for(int i=0;i<8;i++){ int t=t0+i; bool ok=t<T; long a=(r0+t)*6144; rq[i]=ok?F(m[a+cq]):0.f; rk[i]=ok?F(m[a+2048+cq]):0.f; rv[i]=ok&&hv?F(m[a+4096+cv]):0.f; }
      for(int i=0;i<8;i++){ int t=t0+i; if(t<T){ qk[t*129+j]=B2(silu(q0*wq.x+q1*wq.y+q2*wq.z+rq[i]*wq.w),silu(k0*wk.x+k1*wk.y+k2*wk.z+rk[i]*wk.w)); if(hv) vs[t*32+j]=silu(v0*wv.x+v1*wv.y+v2*wv.z+rv[i]*wv.w); }
        q0=q1;q1=q2;q2=rq[i]; k0=k1;k1=k2;k2=rk[i]; v0=v1;v1=v2;v2=rv[i]; } } }
  __syncthreads();
  if(j<T){ float a=0,e=0,s=0; for(int i=0;i<128;i++){ u32 v=qk[j*129+i]; a+=lo(v)*lo(v); e+=hi(v)*hi(v); } qn[j]=rsqrtf(a+1e-6f)*.08838834764831845f; kn[j]=rsqrtf(e+1e-6f); for(int i=0;i<=j;i++) s+=g[i]; cs[j]=s; } __syncthreads();
  for(int i=j;i<T*T;i+=128){ int t=i/T,s=i%T; if(s>t) continue; float a=0,e=0; for(int d=0;d<128;d++){ u32 v=qk[t*129+d]; float k=hi(qk[s*129+d]); a+=lo(v)*k; e+=hi(v)*k; } float f=expf(cs[t]-cs[s])*kn[s]; A[i]=a*f*qn[t]; U[i]=e*f*kn[t]*be[t]; }
  { float a[16],e[16]; for(int i=0;i<16;i++) a[i]=e[i]=0;
    for(int d=0;d<128;d++){ float x=F(sS[d*32+c]); for(int i=0;i<16;i++){ int t=w+i*4; if(t<T){ u32 v=qk[t*129+d]; a[i]+=lo(v)*x; e[i]+=hi(v)*x; } } }
    for(int i=0;i<16;i++){ int t=w+i*4; if(t<T){ float f=expf(cs[t]); sa[t*32+c]=a[i]*f*qn[t]; se[t*32+c]=e[i]*f*kn[t]; } } }
  __syncthreads(); if(w) return;
  for(int t=0;t<T;t++){ float x=be[t]*(vs[t*32+c]-se[t*32+c]),o=sa[t*32+c]; const float* u=U+t*T,*a=A+t*T; for(int s=0;s<t;s++){ float y=vs[s*32+c]; x-=u[s]*y; o+=a[s]*y; } vs[t*32+c]=x; out[((r0+t)*16+h)*128+sl*32+c]=B(o+a[t]*x); }
}
INST(6,0,2,2) INST(6,1,2,2) INST(6,3,2,2) INST(6,4,2,2) INST(6,2,1,4) INST(5,0,2,2) INST(5,1,2,2) INST(5,2,1,4) INST(4,0,2,2) INST(4,1,2,2) INST(4,2,1,4) INST(4,3,2,2) INST(4,4,2,2) INST(5,3,2,2) INST(5,4,2,2)
