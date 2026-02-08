# secp256k1 Geometric Analysis

**Author:** Andrew Dorman ([Hollow Point Labs](https://github.com/ACD421))

Topological and geometric exploration of elliptic curve cryptography. This repository investigates the hidden geometric structure of secp256k1 through torus mappings, fiber bundles, manifold embeddings, quadratic twists, and deep pattern analysis.

The unifying thesis: **Information is Geometry.** The same principle that drives the SGM-Substrate AI research applies here -- if elliptic curve points live on a geometric object, then the structure of that object constrains (and potentially reveals) the relationships between points.

## Structure

### `torus/` -- Torus Topology

| File | Description |
|------|-------------|
| `ecc_torus_topology.py` | Geodesics, Villarceau circles, and the hidden structure of secp256k1 mapped onto a torus. |

### `fiber/` -- Fiber Bundle Analysis

| File | Description |
|------|-------------|
| `fiber_structure_deep.py` | Deep fiber structure analysis: comprehensive investigation of exploitable patterns in fiber bundle projections. |
| `fiber_structure_ultimate.py` | Ultimate fiber structure analysis: exhaustive testing of trapped orbit structure. |

### `manifold/` -- Manifold Geometry

| File | Description |
|------|-------------|
| `manifold_geometry_9d.py` | 9-dimensional manifold embedding using MDS, Isomap, LLE, spectral embedding, t-SNE, PCA, kernel PCA, ICA, and truncated SVD. |

### `twist/` -- Quadratic Twist Analysis

| File | Description |
|------|-------------|
| `quadratic_twist_analysis.py` | Quadratic twist of secp256k1. Factorization n = a^2 + b^2, Gaussian integer analysis, twist curve properties. |

### `patterns/` -- Deep Pattern Analysis

| File | Description |
|------|-------------|
| `secp256k1_deep_analyzer.py` | Deep mathematical analysis searching for potential ECC structural patterns through comprehensive mathematical methods. |
| `hash160_pattern_hunter.py` | Hash160 pattern hunting: statistical analysis of RIPEMD160(SHA256(pubkey)) output distributions. |
| `ecc_bit_entropy_analysis.py` | Bit-level entropy analysis of ECC point coordinates. Julia-set-inspired iteration maps. |
| `chaos_dna_cracker.py` | Chaos theory and DNA-inspired encoding applied to secp256k1 point analysis. |
| `root_cause_detector.py` | Root cause detection: searching for structural anomalies in secp256k1 generator point relationships. |
| `crt_fermat_analysis.py` | CRT (Chinese Remainder Theorem) and Fermat factorization applied to secp256k1 group order analysis. |

### `visualizations/` -- Generated Plots and Data

| Directory | Description |
|-----------|-------------|
| `torus_mapping/` | Torus topology visualizations: fundamental domain, geodesic attacks, manifold test, comprehensive torus mapping. |
| `ecc_true_shape/` | True shape of secp256k1: 3D views, projection grids, dimensionality analysis, point clouds, interconnections, shape fingerprints. |
| `ecc_universal_shape/` | Universal properties: 3D trajectories, convergence comparison, dimensionality analysis, shape classification. |

## Dependencies

```bash
pip install numpy matplotlib scipy scikit-learn
```

## License

MIT License. See [LICENSE](LICENSE) for details.
