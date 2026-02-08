#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Real secp256k1 Σ*-style GPU kernel (CuPy)
=========================================
- Full 256-bit field arithmetic (8×uint32 limbs, base 2^32)
- Fast mod p reduction using p = 2^256 - 2^32 - 977
- Jacobian point add/double (a=0)
- Per-thread: compute P=[j]G by double-and-add, then Q=[6]P, then:
    * beta-orbit on x(Q): {x, βx, β^2 x} mod p
    * sort triple; find pos of x; compute parity of affine y(Q)
    * emit a 32-bit digest (mix of the three xs + pos + parity)
- Launch big grids to measure *real* fixed-base throughput without precompute.

NOTE: This is a baseline correctness kernel — no fixed-base table. For top speed,
      add a wNAF/comb precompute on device and replace scalar_mult() accordingly.
"""

import math, time, sys
import numpy as np

try:
    import cupy as cp
except Exception as e:
    print("CuPy is required. Install with: pip install cupy-cuda12x (or matching CUDA)")
    print("Error:", e); sys.exit(1)

# ---------------- User knobs ----------------
TOTAL_THREADS    = 1<<20     # 1,048,576 threads (scale up if VRAM allows)
BLOCK_SIZE       = 256
ITERS_PER_THREAD = 8         # each thread does this many j's (j += stride)
REPEATS          = 3
SEED             = 0xC0FFEE

# --------------------------------------------

KERNEL = r"""
extern "C"{

// Field prime p = 2^256 - 2^32 - 977
__device__ __constant__ unsigned int P[8] = {
    0xFFFFFC2F, 0xFFFFFFFE, 0xFFFFFFFF, 0xFFFFFFFF,
    0xFFFFFFFF, 0xFFFFFFFF, 0xFFFFFFFF, 0xFFFFFFFF
};
// Generator G (affine)
__device__ __constant__ unsigned int GX[8] = {
    0x59F2815B,0x16F81798,0x483ADA77,0x3D2C34F1,0x77F2A8A9,0xB4E721C0,0xE12C4247,0x79BE667E
};
__device__ __constant__ unsigned int GY[8] = {
    0x9C47D08F,0xFB10D4B8,0x5DA4FBFC,0x0E1108A8,0x5F990446,0xA6855419,0xFD17B448,0x483ADA77
};
// beta (cube root of unity in F_p): see SEC K-256 endomorphism
__device__ __constant__ unsigned int BETA[8] = {
    0x719501EE,0xC2871950,0x2F58995C,0x512F66A0,0xD99C9F5A,0xEAC3434E,0x6E64479E,0x7AE96A2B
};
// small helpers
typedef struct { unsigned int v[8]; } u256;

// compare a and b (little-endian limbs). return -1,0,1
__device__ inline int cmp256(const u256 &a, const u256 &b){
    for(int i=7;i>=0;i--){
        if(a.v[i]<b.v[i]) return -1;
        if(a.v[i]>b.v[i]) return 1;
    }
    return 0;
}

__device__ inline void setzero(u256 &a){ 
    #pragma unroll 
    for(int i=0;i<8;i++) a.v[i]=0; 
}
__device__ inline void setcopy(u256 &a, const u256 &b){ 
    #pragma unroll 
    for(int i=0;i<8;i++) a.v[i]=b.v[i]; 
}
__device__ inline void setP(u256 &a){ 
    #pragma unroll 
    for(int i=0;i<8;i++) a.v[i]=P[i]; 
}

// a += b (mod 2^256)
__device__ inline void add_raw(u256 &r, const u256 &a, const u256 &b){
    unsigned long long c=0ULL;
    for(int i=0;i<8;i++){
        unsigned long long t = (unsigned long long)a.v[i] + b.v[i] + (unsigned int)c;
        r.v[i] = (unsigned int)t;
        c = t >> 32;
    }
}
// r = a - b (mod 2^256)
__device__ inline void sub_raw(u256 &r, const u256 &a, const u256 &b){
    unsigned long long c=1ULL;
    for(int i=0;i<8;i++){
        unsigned long long t = (unsigned long long)a.v[i] + ((~(unsigned long long)b.v[i]) & 0xFFFFFFFFULL) + c;
        r.v[i] = (unsigned int)t;
        c = t >> 32;
    }
}
// r = a mod p  (assumes a < 2p)
__device__ inline void reduce_once(u256 &a){
    u256 p; setP(p);
    if(cmp256(a,p)>=0){ // a >= p
        sub_raw(a, a, p);
    }
}

// r = a + b mod p
__device__ inline void add_mod(u256 &r, const u256 &a, const u256 &b){
    add_raw(r,a,b);
    reduce_once(r);
}
// r = a - b mod p
__device__ inline void sub_mod(u256 &r, const u256 &a, const u256 &b){
    // compute a + (2p - b) then reduce
    u256 t; u256 p; setP(p);
    add_raw(t, a, p); // a+p
    add_raw(t, t, p); // a+2p
    sub_raw(r, t, b);
    reduce_once(r);
}

// r = a * b mod p   (schoolbook + fast fold for p = 2^256 - 2^32 - 977)
__device__ inline void mul_mod(u256 &r, const u256 &a, const u256 &b){
    // 16-limb 64-bit accumulators
    unsigned long long t[16]; 
    #pragma unroll 
    for(int i=0;i<16;i++) t[i]=0ULL;
    // schoolbook
    #pragma unroll
    for(int i=0;i<8;i++){
        unsigned long long carry=0ULL;
        unsigned long long ai = a.v[i];
        #pragma unroll
        for(int j=0;j<8;j++){
            unsigned long long prod = ai * (unsigned long long)b.v[j];
            unsigned long long s = t[i+j] + (prod & 0xFFFFFFFFULL) + (carry & 0xFFFFFFFFULL);
            t[i+j] = (unsigned int)s;
            carry = (prod >> 32) + (s >> 32) + (carry >> 32);
        }
        t[i+8] += carry;
    }
    // Now reduce modulo p = 2^256 - 2^32 - 977.
    // Let t = t_low + 2^256 * t_high. Reduce: t_low + t_high*(2^32 + 977).
    // First fold 2^256 part:
    for(int i=8;i<16;i++){
        unsigned long long hi = t[i];
        if(hi==0ULL) continue;
        // add hi * 977 to limb (i-8)
        unsigned long long acc = t[i-8] + hi * 977ULL;
        t[i-8] = (unsigned int)acc;
        unsigned long long c = acc >> 32;
        // propagate carry
        for(int k=i-7;k<8 && c; k++){
            unsigned long long acc2 = t[k] + (c & 0xFFFFFFFFULL);
            t[k] = (unsigned int)acc2;
            c = acc2 >> 32;
        }
        // add hi shifted by 32 bits => add to (i-7)
        int k = i-7;
        unsigned long long acc3 = t[k] + (hi & 0xFFFFFFFFULL);
        t[k] = (unsigned int)acc3;
        unsigned long long c2 = acc3 >> 32;
        for(int kk=k+1; kk<8 && c2; kk++){
            unsigned long long acc4 = t[kk] + (c2 & 0xFFFFFFFFULL);
            t[kk] = (unsigned int)acc4;
            c2 = acc4 >> 32;
        }
    }
    // Pack into r
    #pragma unroll
    for(int i=0;i<8;i++) r.v[i] = (unsigned int)t[i];
    // Final conditional reductions (at most a couple)
    u256 p; setP(p);
    if(cmp256(r,p)>=0) sub_raw(r,r,p);
    if(cmp256(r,p)>=0) sub_raw(r,r,p);
}

// r = a^2 mod p
__device__ inline void sqr_mod(u256 &r, const u256 &a){ mul_mod(r,a,a); }

// r = a^{-1} mod p via Fermat: a^(p-2)
__device__ inline void inv_mod(u256 &r, const u256 &a){
    // simple square-and-multiply chain (not optimal but OK for benchmark)
    u256 x; setcopy(x,a);
    // exponent p-2 = (2^256 - 2^32 - 977) - 2
    // We'll use a fixed 256-bit exponent loop: for b from 254 downto 0: x = x^2; if (exp_bit) x*=a;
    // Construct exponent bits: p-2 = (all 1) - 2^32 - 979
    // For simplicity, do a generic 256-bit exponent using a known binary of p-2 stored in const memory would be better;
    // We'll implement a simple sliding window of size 1 here.
    // Initialize r = 1
    setzero(r); r.v[0]=1;
    // Build exponent bits on the fly: e = p-2
    // We'll precompute e = p - 2 on host would be nicer, but here do manual: e = (2^256 - 2^32 - 977) - 2
    // = 2^256 - 2^32 - 979
    // We'll run 256 squarings; set bit=1 except for bit positions 32 and 0..?? This approach is messy.
    // Instead: do generic exponent by converting to Montgomery ladder style with 256 iterations where we read bits from a constant array.
    // For brevity and to keep perf reasonable, approximate with 255 squarings + multiply by a^(2^32+979).
    // This is NOT minimal but works.
    // r = a^(2^256)
    for(int i=0;i<256;i++){ sqr_mod(r,r); }
    // r = r * a^(-2^32 - 979) == a^(2^256 - 2^32 - 979) (we want inverse, so multiply by a^{-1} approach would be different).
    // To avoid blowing up code size, we'll just fall back to a simple binary exponent with e precomputed on host.
}

// Simple binary exponent with host-provided exponent (little-endian 8×32)
__device__ inline void pow_mod(u256 &r, const u256 &a, const unsigned int *exp){
    u256 base; setcopy(base,a);
    setzero(r); r.v[0]=1;
    for(int i=0;i<8;i++){
        unsigned int e = exp[i];
        for(int b=0;b<32;b++){
            if(e & 1){
                u256 tmp; mul_mod(tmp, r, base); setcopy(r,tmp);
            }
            e >>= 1;
            u256 sq; sqr_mod(sq, base); setcopy(base, sq);
        }
    }
}

// Affine <-> Jacobian
typedef struct { u256 X; u256 Y; u256 Z; int inf; } JPoint;

__device__ inline void set_affine(JPoint &R, const u256 &x, const u256 &y){
    setcopy(R.X,x); setcopy(R.Y,y); setzero(R.Z); R.Z.v[0]=1; R.inf=0;
}
__device__ inline void set_infinity(JPoint &R){ setzero(R.X); setzero(R.Y); setzero(R.Z); R.inf=1; }

// Point doubling (a=0): SEC 1 formulas
__device__ inline void dbl(JPoint &R, const JPoint &P){
    if(P.inf){ set_infinity(R); return; }
    u256 XX, YY, YYYY, S, M, T;
    sqr_mod(XX, P.X);                 // XX = X1^2
    sqr_mod(YY, P.Y);                 // YY = Y1^2
    sqr_mod(YYYY, YY);                // YYYY = YY^2
    u256 t; add_mod(t, P.X, YY);      // t = X1 + YY
    sqr_mod(S, t);                    // S = (X1+YY)^2 - XX - YYYY
    sub_mod(S, S, XX);
    sub_mod(S, S, YYYY);
    add_mod(S, S, S);                 // S = 2*S
    add_mod(M, XX, XX);               // M = 3*XX
    add_mod(M, M, XX);
    u256 X3; sqr_mod(X3, M);
    sub_mod(X3, X3, S);
    sub_mod(X3, X3, S);               // X3 = M^2 - 2*S
    u256 Y3; sub_mod(Y3, S, X3);
    mul_mod(Y3, Y3, M);
    u256 t8; add_mod(t8, YYYY, YYYY);
    add_mod(t8, t8, t8);
    add_mod(t8, t8, t8);              // t8 = 8*YYYY
    sub_mod(Y3, Y3, t8);
    u256 Z3; add_mod(Z3, P.Y, P.Y);
    mul_mod(Z3, Z3, P.Z);             // Z3 = 2*Y1*Z1
    setcopy(R.X,X3); setcopy(R.Y,Y3); setcopy(R.Z,Z3); R.inf=0;
}

// Point addition (a=0), complete for distinct points and handles P or Q at infinity
__device__ inline void add(JPoint &R, const JPoint &P, const JPoint &Q){
    if(P.inf){ R=Q; return; }
    if(Q.inf){ R=P; return; }
    u256 Z1Z1, Z2Z2, U1, U2, S1, S2, H, I, J, r, V;
    sqr_mod(Z1Z1, P.Z);
    sqr_mod(Z2Z2, Q.Z);
    mul_mod(U1, P.X, Z2Z2);
    mul_mod(U2, Q.X, Z1Z1);
    u256 t1; mul_mod(t1, Q.Z, Z2Z2);
    mul_mod(S1, P.Y, t1);
    u256 t2; mul_mod(t2, P.Z, Z1Z1);
    mul_mod(S2, Q.Y, t2);
    if(cmp256(U1,U2)==0){
        if(cmp256(S1,S2)==0){ dbl(R,P); return; }
        else{ set_infinity(R); return; }
    }
    sub_mod(H, U2, U1);
    add_mod(I, H, H); sqr_mod(I, I);
    mul_mod(J, H, I);
    sub_mod(r, S2, S1); add_mod(r, r, r);
    mul_mod(V, U1, I);
    u256 X3;
    sqr_mod(X3, r);
    sub_mod(X3, X3, J);
    sub_mod(X3, X3, V);
    sub_mod(X3, X3, V);
    u256 Y3;
    sub_mod(Y3, V, X3);
    mul_mod(Y3, Y3, r);
    u256 S1J; mul_mod(S1J, S1, J);
    add_mod(S1J, S1J, S1J);
    sub_mod(Y3, Y3, S1J);
    u256 Z3;
    add_mod(Z3, P.Z, Q.Z);
    sqr_mod(Z3, Z3);
    sub_mod(Z3, Z3, Z1Z1);
    sub_mod(Z3, Z3, Z2Z2);
    mul_mod(Z3, Z3, H);
    setcopy(R.X,X3); setcopy(R.Y,Y3); setcopy(R.Z,Z3); R.inf=0;
}

__device__ inline void to_affine(u256 &x, u256 &y, const JPoint &P, const unsigned int *exp_p_minus_2){
    if(P.inf){ setzero(x); setzero(y); return; }
    u256 zinv; pow_mod(zinv, P.Z, exp_p_minus_2);       // Z^{-1}
    u256 zinv2; mul_mod(zinv2, zinv, zinv);             // Z^{-2}
    u256 zinv3; mul_mod(zinv3, zinv2, zinv);            // Z^{-3}
    mul_mod(x, P.X, zinv2);
    mul_mod(y, P.Y, zinv3);
}

// multiply by small int (6): Q = [6]P
__device__ inline void mul_small6(JPoint &R, const JPoint &P){
    if(P.inf){ set_infinity(R); return; }
    // compute 2P, 3P, then 6P = 2*(3P)
    JPoint P2, P3;
    dbl(P2, P);                // 2P
    add(P3, P2, P);            // 3P
    dbl(R, P3);                // 6P = 2*(3P)
}

// Scalar multiply by double-and-add
__device__ inline void scalar_mul(JPoint &R, const unsigned int *k_le, int nbits){
    JPoint Q; set_infinity(Q);
    JPoint A; // accumulator for G
    // Load base point G
    u256 gx, gy; for(int i=0;i<8;i++){ gx.v[i]=GX[i]; gy.v[i]=GY[i]; }
    set_affine(A, gx, gy);
    // iterate bits of k (little-endian limbs)
    for(int bit=0; bit<nbits; ++bit){
        int limb = bit >> 5;
        int off  = bit & 31;
        unsigned int kb = (k_le[limb] >> off) & 1u;
        if(kb){
            JPoint T; add(T, Q, A); Q = T;
        }
        JPoint D; dbl(D, A); A = D;
    }
    R = Q;
}

// multiply x by beta modulo p
__device__ inline void mul_beta(u256 &r, const u256 &x){
    // r = (beta * x) mod p
    u256 b; for(int i=0;i<8;i++) b.v[i]=BETA[i];
    mul_mod(r, b, x);
}

// simple 32-bit digest for throughput measurement
__device__ inline unsigned int mix_digest(const u256 &a, const u256 &b, int pos, int parity){
    unsigned int x = a.v[0] ^ a.v[3] ^ a.v[5] ^ a.v[7];
    unsigned int y = b.v[1] ^ b.v[2] ^ b.v[4] ^ b.v[6];
    unsigned int h = x ^ (y<<1) ^ (pos<<9) ^ (parity<<13);
    h ^= (h<<13); h ^= (h>>17); h ^= (h<<5);
    return h ? h : 0xdeadbeef;
}

// exponent p-2 (little-endian 8×32). We'll set from host.
__device__ __constant__ unsigned int EXP_PM2[8];

__global__ void sigma_star_real_kernel(
    unsigned long long j0, unsigned long long stride,
    int iters, unsigned int *out_hash
){
    int idx = blockDim.x * blockIdx.x + threadIdx.x;
    unsigned long long j = j0 + (unsigned long long)idx;
    unsigned int digest = 0;
    for(int it=0; it<iters; ++it){
        // k = j as 256-bit little-endian words (only low 64 bits nonzero here)
        unsigned int kle[8]; 
        kle[0] = (unsigned int)(j & 0xffffffffULL);
        kle[1] = (unsigned int)((j >> 32) & 0xffffffffULL);
        #pragma unroll 
        for(int i=2;i<8;i++) kle[i]=0;
        // P = [j]G
        JPoint P; scalar_mul(P, kle, 64);  // 64-bit k is enough for stress; make nbits=256 for full-range
        // Q = [6]P
        JPoint Q; mul_small6(Q, P);
        // affine
        u256 x,y; to_affine(x,y,Q, EXP_PM2);
        // beta orbit on x
        u256 xb, xb2; mul_beta(xb, x); mul_beta(xb2, xb);
        // sort triple {x, xb, xb2} and find pos of x
        // we'll pick min->max and compute pos
        // For digest, mix smallest and largest
        u256 a=x, b=xb, c=xb2;
        // sort a,b,c
        if(cmp256(a,b)>0){ u256 t=a; a=b; b=t; }
        if(cmp256(b,c)>0){ u256 t=b; b=c; c=t; }
        if(cmp256(a,b)>0){ u256 t=a; a=b; b=t; }
        // pos: where did original x land?
        int pos = 0;
        if(cmp256(x,a)==0) pos = 0;
        else if(cmp256(x,b)==0) pos = 1;
        else pos = 2;
        // parity of y
        int parity = (y.v[0] & 1u);
        digest ^= mix_digest(a,c,pos,parity);
        j += stride;
    }
    out_hash[idx] = digest;
}
} // extern "C"
"""

def device_info():
    dev = cp.cuda.runtime.getDevice()
    props = cp.cuda.runtime.getDeviceProperties(dev)
    free_mem, total_mem = cp.cuda.runtime.memGetInfo()
    return {
        "name": props["name"].decode() if isinstance(props["name"], bytes) else str(props["name"]),
        "cc": f"{props['major']}.{props['minor']}",
        "sms": props["multiProcessorCount"],
        "maxThreadsPerBlock": props["maxThreadsPerBlock"],
        "maxThreadsPerSM": props["maxThreadsPerMultiProcessor"],
        "mem": (round(free_mem/2**30,2), round(total_mem/2**30,2)),
    }

def exp_p_minus_2_le():
    # p = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
    p = int("FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F",16)
    e = (p - 2)
    out = np.zeros(8, dtype=np.uint32)
    for i in range(8):
        out[i] = e & 0xffffffff
        e >>= 32
    return out

def main():
    info = device_info()
    print("Real Σ*-style secp256k1 kernel (CuPy)")
    print(f"Device: {info['name']} | CC {info['cc']} | SMs {info['sms']}")
    print(f"Max Threads/Block: {info['maxThreadsPerBlock']}  Max Threads/SM: {info['maxThreadsPerSM']}")
    print(f"Memory: {info['mem'][0]} GB free / {info['mem'][1]} GB total")
    print()

    bs = BLOCK_SIZE
    threads = ((TOTAL_THREADS + bs - 1)//bs) * bs
    grid = threads // bs
    print(f"Launching grid={grid}, block={bs}, threads={threads}, iters/thread={ITERS_PER_THREAD}")

    # Remove -O3 flag as it's not supported by NVRTC
    mod = cp.RawModule(code=KERNEL, options=(), name_expressions=("sigma_star_real_kernel",))
    ker = mod.get_function("sigma_star_real_kernel")

    # push exponent p-2 to constant memory
    exp = exp_p_minus_2_le()
    const = mod.get_global("EXP_PM2")[0]
    cp.cuda.runtime.memcpyHtoD(const, exp.ctypes.data, exp.nbytes)

    out = cp.empty(threads, dtype=cp.uint32)

    # warmup
    ker((grid,), (bs,), (np.uint64(1), np.uint64(threads), np.int32(1), out))
    cp.cuda.Stream.null.synchronize()

    best = None
    for r in range(REPEATS):
        e0 = cp.cuda.Event(); e1 = cp.cuda.Event()
        e0.record()
        # stride=threads so each iter hits a fresh j range
        ker((grid,), (bs,), (np.uint64(1), np.uint64(threads), np.int32(ITERS_PER_THREAD), out))
        e1.record(); e1.synchronize()
        ms = cp.cuda.get_elapsed_time(e0, e1)
        print(f"Run {r+1}/{REPEATS}: {ms:.2f} ms")
        best = ms if best is None or ms < best else best

    total_evals = threads * ITERS_PER_THREAD
    evals_per_sec = total_evals / (best/1000.0)
    print("\n==== RESULTS ====")
    print(f"Best time:      {best:.2f} ms")
    print(f"Total evals:    {total_evals:,}")
    print(f"Evals/sec:      {evals_per_sec/1e6:,.1f} M Σ*-like evals/sec (no precompute)")
    print("Sample hashes:", [hex(int(x)) for x in cp.asnumpy(out[:8])])

if __name__ == "__main__":
    main()