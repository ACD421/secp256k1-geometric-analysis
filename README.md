<div align="center">

# secp256k1 Geometric Analysis

### Torus Mapping, Orbit Structure, and Topological Exploration of Elliptic Curve Cryptography

[![Proprietary](https://img.shields.io/badge/License-Proprietary-red.svg)](LICENSE)

</div>

---

Geometric and topological analysis of the secp256k1 elliptic curve. Maps curve points onto torus surfaces, analyzes orbit structure under the GLV endomorphism, investigates fiber bundle decomposition, and applies dimensionality reduction (PCA, t-SNE, Isomap, spectral embedding) to identify structural patterns in the key-to-address pipeline. Includes GPU-accelerated kernels (CuPy) for batch point operations.

## Repository Structure

```
secp256k1-geometric-analysis/
├── artifacts/                   # Generated analysis outputs
│   ├── attack_analysis/         #   Attack vector analysis reports and plots
│   ├── attack_optimized/        #   Parallel attack performance benchmarks
│   ├── chaos_exploit/           #   Chaotic dynamics exploitation results
│   ├── deep_analysis/           #   Deep fiber analysis reports
│   ├── ecc_torus_mapping/       #   Clifford torus, geodesic, and quotient structure plots
│   ├── multi_target_plots/      #   Multi-target evolution round snapshots
│   ├── orbit_analysis/          #   Orbit structure reports and torus plots
│   ├── topology_plots/          #   Topological embedding visualizations
│   └── ultimate_analysis/       #   Combined analysis reports
├── fiber/                       # Fiber bundle structure analysis
├── known_key_scripts/           # Statistical analysis using solved keys as ground truth
├── manifold/                    # 9-dimensional manifold geometry with PCA, t-SNE, Isomap,
│                                #   spectral embedding, kernel PCA, ICA, NMF, and SVD
├── nobus/                       # NOBUS (nobody-but-us) backdoor analysis and Dual EC DRBG investigation
├── patterns/                    # Pattern detection: chaos, CRT-Fermat, entropy, Hash160 hunting
├── scanners/                    # Orbit and torus coordinate scanners
├── sigma_star/                  # Sigma-star GPU kernel: beta-orbit computation, cross-curve
│                                #   analysis, and end-to-end CuPy batch processing
├── torus/                       # Torus topology: geodesics, Villarceau circles, elliptic
│                                #   function integration, and coordinate mapping
├── twist/                       # Quadratic twist analysis: twist order computation and
│                                #   small-factor enumeration
└── visualizations/              # High-resolution renderings
    ├── ecc_true_shape/          #   3D comprehensive and UHD views
    ├── ecc_universal_shape/     #   Universal shape visualizations
    └── torus_mapping/           #   Torus coordinate mapping plots
```

## Technical Methods

- **Torus mapping**: Parameterizes secp256k1 points as (theta, phi) coordinates on a Clifford torus with configurable major/minor radii; computes geodesics using elliptic function integration (`scipy.special.ellipj`)
- **Orbit analysis**: Computes beta-orbits under the cube-root-of-unity endomorphism: for each point Q, produces {x(Q), beta*x(Q), beta^2*x(Q) mod p}, analyzes orbit sorting and parity structure
- **Fiber decomposition**: Partitions the key space into 256 fibers, measures intra-fiber vs inter-fiber distance distributions, analyzes sub-fiber granularity
- **Manifold embedding**: Applies 9 dimensionality reduction methods (PCA, kernel PCA, ICA, NMF, truncated SVD, MDS, Isomap, LLE, spectral embedding, t-SNE) to point coordinate vectors to detect low-dimensional structure
- **Sigma-star GPU kernel**: CuPy raw kernel implementing full 256-bit field arithmetic (8x uint32 limbs), Jacobian point add/double, and per-thread beta-orbit computation with configurable grid size
- **Quadratic twist**: Computes twist order #E'(Fp) = 2(p+1) - n and factors small primes from the twist group order
- **NOBUS/Dual EC**: Analyzes Dual EC DRBG point relationships and suspicious parameter choices

## Requirements

- Python 3.10+
- Core: `numpy`, `ecdsa`, `pycryptodome`, `gmpy2`
- Visualization: `matplotlib`, `seaborn`
- Embedding: `scikit-learn`, `scipy`
- GPU: `cupy` (CUDA 12.x)

## Author

**Andrew Dorman**
Independent Researcher -- Southlake, TX
GitHub: [ACD421](https://github.com/ACD421)
