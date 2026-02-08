#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
End-to-End Σ* Lane Inspector (CuPy, secp256k1)
==============================================
- Input: secp256k1 public key hex (compressed/uncompressed). Blank = random key.
- GPU computes the six μ-lanes via endomorphism φ: (x,y) -> (βx, y) and negation.
- For each lane: computes [6]*lane, affine, β-orbit triple on x, sorts it, returns pos & parity.
- CPU computes Σ* hash per lane and prints results.

Requires: cupy matching your CUDA (e.g., pip install cupy-cuda12x)
"""

import sys, os, math, binascii, secrets
import numpy as np

try:
    import cupy as cp
except Exception as e:
    print("CuPy required. Install with: pip install cupy-cuda12x (or matching CUDA)")
    print("Error:", e); sys.exit(1)

from hashlib import sha256

# secp256k1 constants
P_HEX = "FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F"
P = int(P_HEX, 16)

BETA_HEX = "7AE96A2B657C07106E64479EAC3434E99CF0497512F58995C1396C28719501EE"
BETA = int(BETA_HEX, 16)

GX = int("79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798",16)
GY = int("483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8",16)

# Utilities
def be_bytes32(x: int) -> bytes:
    return x.to_bytes(32, 'big')

def parse_pubkey_hex(h: str):
    h = h.strip().lower()
    if h.startswith("0x"): h = h[2:]
    b = bytes.fromhex(h)
    if len(b) == 33 and b[0] in (2,3):
        x = int.from_bytes(b[1:], 'big')
        # y^2 = x^3 + 7 mod p
        y2 = (pow(x,3,P) + 7) % P
        y = pow(y2, (P+1)//4, P)  # since p=3 mod 4
        if (y & 1) != (b[0] & 1):
            y = (-y) % P
        return x, y
    elif len(b) == 65 and b[0] == 4:
        x = int.from_bytes(b[1:33], 'big')
        y = int.from_bytes(b[33:], 'big')
        if (y*y - (x*x%P*x + 7)) % P != 0:
            raise ValueError("Point is not on secp256k1")
        return x, y
    else:
        raise ValueError("Unrecognized pubkey format. Use 33-byte compressed (02/03...) or 65-byte uncompressed (04...).")

KERNEL = r"""
extern "C"{
#include <stdint.h>

// Field prime p = 2^256 - 2^32 - 977
__device__ __constant__ unsigned int P[8] = {
    0xFFFFFC2F, 0xFFFFFFFE, 0xFFFFFFFF, 0xFFFFFFFF,
    0xFFFFFFFF, 0xFFFFFFFF, 0xFFFFFFFF, 0xFFFFFFFF
};
// beta (cube root of unity in F_p): see SEC K-256 endomorphism
__device__ __constant__ unsigned int BETA[8] = {
    0x719501EE,0xC2871950,0x2F58995C,0x512F66A0,0xD99C9F5A,0xEAC3434E,0x6E64479E,0x7AE96A2B
};

typedef struct { unsigned int v[8]; } u256;
typedef struct { u256 X; u256 Y; u256 Z; int inf; } JPoint;

__device__ inline int cmp256(const u256 &a, const u256 &b){
    for(int i=7;i>=0;i--){
        if(a.v[i]<b.v[i]) return -1;
        if(a.v[i]>b.v[i]) return 1;
    }
    return 0;
}
__device__ inline void setzero(u256 &a){ #pragma unroll for(int i=0;i<8;i++) a.v[i]=0; }
__device__ inline void setcopy(u256 &a, const u256 &b){ #pragma unroll for(int i=0;i<8;i++) a.v[i]=b.v[i]; }
__device__ inline void setP(u256 &a){ #pragma unroll for(int i=0;i<8;i++) a.v[i]=P[i]; }

// raw add/sub
__device__ inline void add_raw(u256 &r, const u256 &a, const u256 &b){
    unsigned long long c=0ULL;
    for(int i=0;i<8;i++){
        unsigned long long t = (unsigned long long)a.v[i] + b.v[i] + (unsigned int)c;
        r.v[i] = (unsigned int)t;
        c = t >> 32;
    }
}
__device__ inline void sub_raw(u256 &r, const u256 &a, const u256 &b){
    unsigned long long c=1ULL;
    for(int i=0;i<8;i++){
        unsigned long long t = (unsigned long long)a.v[i] + ((~(unsigned long long)b.v[i]) & 0xFFFFFFFFULL) + c;
        r.v[i] = (unsigned int)t;
        c = t >> 32;
    }
}
__device__ inline void reduce_once(u256 &a){
    u256 p; setP(p);
    if(cmp256(a,p)>=0) sub_raw(a,a,p);
}
__device__ inline void add_mod(u256 &r, const u256 &a, const u256 &b){ add_raw(r,a,b); reduce_once(r); }
__device__ inline void sub_mod(u256 &r, const u256 &a, const u256 &b){
    u256 t; u256 p; setP(p);
    add_raw(t,a,p); add_raw(t,t,p); sub_raw(r,t,b); reduce_once(r);
}
// mul mod p with fast fold for p=2^256-2^32-977
__device__ inline void mul_mod(u256 &r, const u256 &a, const u256 &b){
    unsigned long long t[16]; #pragma unroll for(int i=0;i<16;i++) t[i]=0ULL;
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
    // fold high into low: add hi*977 to low limb and hi shifted by 32 bits
    for(int i=8;i<16;i++){
        unsigned long long hi = t[i];
        if(!hi) continue;
        // add hi*977 to t[i-8]
        unsigned long long acc = t[i-8] + hi * 977ULL;
        t[i-8] = (unsigned int)acc;
        unsigned long long c = acc >> 32;
        for(int k=i-7;k<8 && c; k++){
            unsigned long long acc2 = t[k] + (c & 0xFFFFFFFFULL);
            t[k] = (unsigned int)acc2;
            c = acc2 >> 32;
        }
        // add hi shifted 32 -> to t[i-7]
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
    #pragma unroll
    for(int i=0;i<8;i++) r.v[i] = (unsigned int)t[i];
    u256 p; setP(p);
    if(cmp256(r,p)>=0) sub_raw(r,r,p);
    if(cmp256(r,p)>=0) sub_raw(r,r,p);
}
__device__ inline void sqr_mod(u256 &r, const u256 &a){ mul_mod(r,a,a); }

// Jacobian ops (a=0)
__device__ inline void set_infinity(JPoint &R){ setzero(R.X); setzero(R.Y); setzero(R.Z); R.inf=1; }
__device__ inline void set_affine(JPoint &R, const u256 &x, const u256 &y){ setcopy(R.X,x); setcopy(R.Y,y); setzero(R.Z); R.Z.v[0]=1; R.inf=0; }

__device__ inline void dbl(JPoint &R, const JPoint &P){
    if(P.inf){ set_infinity(R); return; }
    u256 XX, YY, YYYY, S, M, t, X3, Y3, Z3, t8;
    sqr_mod(XX, P.X);
    sqr_mod(YY, P.Y);
    sqr_mod(YYYY, YY);
    add_mod(t, P.X, YY); sqr_mod(S, t); sub_mod(S, S, XX); sub_mod(S, S, YYYY); add_mod(S, S, S);
    add_mod(M, XX, XX); add_mod(M, M, XX);
    sqr_mod(X3, M); sub_mod(X3, X3, S); sub_mod(X3, X3, S);
    sub_mod(Y3, S, X3); mul_mod(Y3, Y3, M);
    add_mod(t8, YYYY, YYYY); add_mod(t8, t8, t8); add_mod(t8, t8, t8);
    sub_mod(Y3, Y3, t8);
    add_mod(Z3, P.Y, P.Y); mul_mod(Z3, Z3, P.Z);
    setcopy(R.X,X3); setcopy(R.Y,Y3); setcopy(R.Z,Z3); R.inf=0;
}

__device__ inline void add(JPoint &R, const JPoint &P, const JPoint &Q){
    if(P.inf){ R=Q; return; } if(Q.inf){ R=P; return; }
    u256 Z1Z1, Z2Z2, U1, U2, S1, S2, H, I, J, r, V, X3, Y3, Z3, S1J, t1,t2;
    sqr_mod(Z1Z1, P.Z);
    sqr_mod(Z2Z2, Q.Z);
    mul_mod(U1, P.X, Z2Z2);
    mul_mod(U2, Q.X, Z1Z1);
    mul_mod(t1, Q.Z, Z2Z2); mul_mod(S1, P.Y, t1);
    mul_mod(t2, P.Z, Z1Z1); mul_mod(S2, Q.Y, t2);
    if(cmp256(U1,U2)==0){
        if(cmp256(S1,S2)==0){ dbl(R,P); return; } else { set_infinity(R); return; }
    }
    sub_mod(H, U2, U1);
    add_mod(I, H, H); sqr_mod(I, I);
    mul_mod(J, H, I);
    sub_mod(r, S2, S1); add_mod(r, r, r);
    mul_mod(V, U1, I);
    sqr_mod(X3, r);
    sub_mod(X3, X3, J);
    sub_mod(X3, X3, V);
    sub_mod(X3, X3, V);
    sub_mod(Y3, V, X3); mul_mod(Y3, Y3, r);
    mul_mod(S1J, S1, J); add_mod(S1J, S1J, S1J); sub_mod(Y3, Y3, S1J);
    add_mod(Z3, P.Z, Q.Z); sqr_mod(Z3, Z3); sub_mod(Z3, Z3, Z1Z1); sub_mod(Z3, Z3, Z2Z2); mul_mod(Z3, Z3, H);
    setcopy(R.X,X3); setcopy(R.Y,Y3); setcopy(R.Z,Z3); R.inf=0;
}

__device__ inline void to_affine(u256 &x, u256 &y, const JPoint &P, const unsigned int *exp_pm2){
    if(P.inf){ setzero(x); setzero(y); return; }
    // zinv = z^(p-2)
    u256 zinv, zinv2, zinv3, x1,y1, base, acc;
    // binary exponentiation
    // r = 1
    setzero(zinv); zinv.v[0]=1;
    setcopy(base, P.Z);
    for(int i=0;i<8;i++){
        unsigned int e = exp_pm2[i];
        for(int b=0;b<32;b++){
            if(e & 1){
                u256 tmp; mul_mod(tmp, zinv, base); setcopy(zinv, tmp);
            }
            e >>= 1;
            u256 sq; sqr_mod(sq, base); setcopy(base, sq);
        }
    }
    mul_mod(zinv2, zinv, zinv);
    mul_mod(zinv3, zinv2, zinv);
    mul_mod(x1, P.X, zinv2);
    mul_mod(y1, P.Y, zinv3);
    setcopy(x, x1); setcopy(y, y1);
}

__device__ inline void mul_small6(JPoint &R, const JPoint &P){
    if(P.inf){ set_infinity(R); return; }
    JPoint P2, P3;
    dbl(P2, P); add(P3, P2, P); dbl(R, P3);
}

__device__ inline void mul_beta(u256 &r, const u256 &x){
    u256 b; for(int i=0;i<8;i++) b.v[i]=BETA[i];
    mul_mod(r, b, x);
}

// EXP(p-2) provided by host (little-endian limbs)
__device__ __constant__ unsigned int EXP_PM2[8];

// Input: affine P=(x,y) in 8×u32 little-endian
// Output per lane i=0..5:
//   xs_sorted[i][3][8]  (sorted β-orbit of x([6]*lane_i(P)))
//   pos[i]              (index 0..2 where original x landed in sorted triple)
//   parity[i]           (y([6]*lane_i(P)) & 1)
__global__ void sigma_star_lanes(
    const unsigned int *Px, const unsigned int *Py,
    unsigned int *xs_sorted, unsigned int *pos, unsigned int *parity
){
    // Single-thread kernel: compute 6 lanes for one input P.
    if (blockIdx.x != 0 || threadIdx.x != 0) return;

    // load P
    u256 x,y; for(int i=0;i<8;i++){ x.v[i]=Px[i]; y.v[i]=Py[i]; }
    JPoint P; set_affine(P, x, y);

    // lanes: 0:P, 1:φ(P), 2:φ^2(P), 3:-P, 4:-φ(P), 5:-φ^2(P)
    JPoint lanes[6];
    // φ(P) = (βx, y) in affine; convert to Jacobian with Z=1
    lanes[0] = P;
    // φ(P)
    u256 bx; mul_beta(bx, x);
    JPoint Ph; set_affine(Ph, bx, y);
    lanes[1] = Ph;
    // φ^2(P)
    u256 bx2; mul_beta(bx2, bx);
    JPoint Ph2; set_affine(Ph2, bx2, y);
    lanes[2] = Ph2;
    // negatives
    JPoint N0=lanes[0], N1=lanes[1], N2=lanes[2];
    // negate Y: y -> p - y
    u256 py; for(int i=0;i<8;i++) py.v[i]=P[i];
    sub_mod(N0.Y, N0.Y, py);
    sub_mod(N1.Y, N1.Y, py);
    sub_mod(N2.Y, N2.Y, py);
    lanes[3]=N0; lanes[4]=N1; lanes[5]=N2;

    // process each lane
    for(int i=0;i<6;i++){
        // Q = [6]*lane
        JPoint Q; mul_small6(Q, lanes[i]);
        // affine
        u256 ax, ay; to_affine(ax, ay, Q, EXP_PM2);
        // β orbit
        u256 bx1; mul_beta(bx1, ax);
        u256 bx2b; mul_beta(bx2b, bx1);
        // copy to a,b,c
        u256 a=ax, b=bx1, c=bx2b;
        // sort a,b,c ascending
        if(cmp256(a,b)>0){ u256 t=a; a=b; b=t; }
        if(cmp256(b,c)>0){ u256 t=b; b=c; c=t; }
        if(cmp256(a,b)>0){ u256 t=a; a=b; b=t; }
        // pos of original ax in sorted triple
        int pidx = (cmp256(ax,a)==0) ? 0 : (cmp256(ax,b)==0 ? 1 : 2);
        // parity bit
        int par = (ay.v[0] & 1u);
        // write outputs
        // xs_sorted layout: [lane][slot 0..2][limb 0..7] contiguous
        unsigned int *dst = xs_sorted + (i*3*8);
        for(int k=0;k<8;k++) dst[0*8 + k] = a.v[k];
        for(int k=0;k<8;k++) dst[1*8 + k] = b.v[k];
        for(int k=0;k<8;k++) dst[2*8 + k] = c.v[k];
        pos[i] = (unsigned int)pidx;
        parity[i] = (unsigned int)par;
    }
}
} // extern "C"
"""

def to_le8x32(x: int) -> np.ndarray:
    out = np.zeros(8, dtype=np.uint32)
    for i in range(8):
        out[i] = x & 0xffffffff
        x >>= 32
    return out

def from_le8x32(a: np.ndarray) -> int:
    assert a.shape == (8,)
    x = 0
    for i in range(7,-1,-1):
        x = (x<<32) | int(a[i])
    return x

def main():
    # Prompt user
    try:
        pk = input("Enter secp256k1 public key hex (compressed/uncompressed). Leave blank for random: ").strip()
    except EOFError:
        pk = ""
    if not pk:
        # random scalar k, compute P on CPU for simplicity
        k = secrets.randbelow((1<<256)-1) | 1
        # compute P=[k]G in python (slow but one-off)
        # minimal double-and-add
        def point_add(Pt, Qt):
            if Pt is None: return Qt
            if Qt is None: return Pt
            x1,y1 = Pt; x2,y2 = Qt
            if x1 == x2 and (y1+y2) % P == 0: return None
            if Pt == Qt:
                s = (3*x1*x1) * pow(2*y1, P-2, P) % P
            else:
                s = (y2-y1) * pow((x2-x1) % P, P-2, P) % P
            x3 = (s*s - x1 - x2) % P
            y3 = (s*(x1 - x3) - y1) % P
            return (x3,y3)
        def scalar_mul_cpu(k, G):
            R=None; A=G
            while k:
                if k & 1: R = point_add(R, A)
                A = point_add(A, A)
                k >>= 1
            return R
        x,y = scalar_mul_cpu(k, (GX,GY))
        print(f"[info] Random key used. k (hidden). P = ({hex(x)}, {hex(y)})")
    else:
        x,y = parse_pubkey_hex(pk)
        print(f"[info] Parsed P = ({hex(x)}, {hex(y)})")

    # Prepare device
    mod = cp.RawModule(code=KERNEL, options=("-O3",), name_expressions=("sigma_star_lanes",))
    ker = mod.get_function("sigma_star_lanes")

    # Upload P (little-endian limbs)
    Px = cp.asarray(to_le8x32(x))
    Py = cp.asarray(to_le8x32(y))

    # Prepare outputs
    xs_sorted = cp.empty((6,3,8), dtype=cp.uint32)
    pos = cp.empty(6, dtype=cp.uint32)
    parity = cp.empty(6, dtype=cp.uint32)

    # Push exponent p-2 (little-endian 8×32) into constant memory
    e = int(P_HEX,16) - 2
    exp = np.zeros(8, dtype=np.uint32)
    for i in range(8):
        exp[i] = e & 0xffffffff
        e >>= 32
    const = mod.get_global("EXP_PM2")[0]
    cp.cuda.runtime.memcpyHtoD(const, exp.ctypes.data, exp.nbytes)

    # Launch single-thread kernel
    ker((1,), (1,), (Px, Py, xs_sorted, pos, parity))
    cp.cuda.Stream.null.synchronize()

    xs = cp.asnumpy(xs_sorted).reshape(6,3,8)
    pos_h = cp.asnumpy(pos)
    parity_h = cp.asnumpy(parity)

    # Build Σ0 and Σ* per lane
    print("\n=== Lane Signatures (Σ0 multiset, Σ* digest) ===")
    sig0_ref = None
    for i in range(6):
        xs_be = [ from_le8x32(xs[i,j]) for j in range(3) ]
        # Σ0: sorted big-endian hex triple
        sig0 = tuple(be_bytes32(v).hex() for v in xs_be)
        if sig0_ref is None:
            sig0_ref = sig0
        same = ("(match Σ0)" if sig0 == sig0_ref else "(DIFF?)")
        # Σ*: SHA256(sorted_xs || pos || parity)[:20]
        digest_input = b''.join(be_bytes32(v) for v in xs_be) + bytes([int(pos_h[i]) & 0xFF, int(parity_h[i]) & 0xFF])
        sig_star = sha256(digest_input).digest()[:20].hex()
        print(f"Lane {i}: pos={int(pos_h[i])} parity={int(parity_h[i])}  Σ0={sig0[0][:8]}..,{sig0[1][:8]}..,{sig0[2][:8]}.. {same}  Σ*[:20]={sig_star}")

    # Quick invariance/rotation sanity:
    all_same = all(tuple(be_bytes32(from_le8x32(xs[i,j])) for j in range(3)) == tuple(be_bytes32(from_le8x32(xs[0,j])) for j in range(3)) for i in range(6))
    print("\nΣ0 invariance across lanes:", "OK" if all_same else "MISMATCH")
    print("pos sequence:", list(map(int, pos_h)))
    print("parity sequence:", list(map(int, parity_h)))
    print("\nExpect: pos rotates mod 3 across φ-steps; parity flips after 3 lanes due to μ^3 = -1.")

if __name__ == "__main__":
    main()
