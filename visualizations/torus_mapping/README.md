# ECC Torus Analysis Results

This folder contains visualizations of Bitcoin's elliptic curve cryptography (secp256k1) mapped onto a toroidal manifold, revealing hidden geometric structures and potential vulnerabilities.

## Generated Visualizations

### 1. `ecc_manifold_test.png`
**UMAP Manifold Analysis**
- Shows how random keys and their transformations cluster in high-dimensional space
- Red points: True ECC private keys
- Blue points: Transformed random keys
- Green stars: "Close encounters" where transforms get suspiciously close to true keys
- Tests if mathematical transformations alone create exploitable structure

### 2. `ecc_torus_comprehensive.png`
**Complete Torus Structure Analysis (4x3 grid)**

#### Row 1:
- **Keys Mapped to Torus**: Direct mapping of private keys to 3D torus coordinates
- **Standard Geodesics**: Meridians (blue) and parallels (red) on the torus
- **Villarceau Circles**: Special flat geodesics that could provide optimal attack paths

#### Row 2:
- **Shortcut Paths**: Direct lines from private keys to their hash160 addresses
- **Transform Paths**: Isogenic covering maps showing how transforms wind around torus
- **Transform Density Heatmap**: Where transforms concentrate on the torus surface

#### Row 3:
- **Success Rate**: Attack success probability vs distance
- **Fundamental Domain**: Structure created by Fermat factorization
- **Invalid Curve Points**: How dangerous invalid points map to torus

#### Row 4:
- **Shortcut Effectiveness**: Comparison of different transform strategies
- **Key Space Energy**: "Energy landscape" showing transform costs
- **Coset Adjacency**: How different cosets connect via transforms

### 3. `ecc_geodesic_attacks.png`
**Geodesic Attack Path Analysis (3x3 grid)**

#### Row 1:
- **Multiple Geodesic Paths**: Different routes between keys on torus
- **Private Key -> Hash160 Lines**: Straight-line paths through torus
- **Invalid Points on Torus**: Mapping of dangerous invalid curve points

#### Row 2:
- **Fermat Sub-Tori**: Smaller tori created by Fermat factorization
- **Geodesic Curvature**: Heatmap of Gaussian curvature
- **Attack Success Regions**: Probability map of successful attacks

#### Row 3:
- **Cyclic Paths**: Repeating patterns on the torus
- **Distance Metrics**: Comparison of Euclidean vs geodesic vs Hamming
- **Critical Points**: Where attacks are most likely to succeed

### 4. `ecc_fundamental_domain.png`
**Fundamental Domain Analysis (2x2 grid)**

#### Top Row:
- **Unrolled Torus**: Shows private key -> hash160 paths as lines on flat band
- **Extended Domain**: 3x3 copies showing how paths wrap around

#### Bottom Row:
- **Path Linearity**: Deviation of paths from perfect straight lines
- **Statistics**: Distribution of geodesic path lengths and success rates

This visualization proves whether the private key to hash160 mappings form true geodesics (straight lines when the torus is unrolled into a rectangular band).

## Key Findings

### 1. **Toroidal Structure**
- Bitcoin's key space naturally maps to a torus (donut shape)
- This isn't arbitrary - it reflects the underlying elliptic curve mathematics
- The Fermat factorization n = a^2 + b^2 creates natural "channels" on the torus

### 2. **Geodesic Shortcuts**
- Multiple paths exist between any two keys
- Some paths are significantly shorter than others
- Villarceau circles provide flat geodesics that could be exploited

### 3. **Invalid Point Vulnerabilities**
The dangerous invalid points cluster in specific torus regions:
- (7, 7)
- (55066263022277343669578718895168534326250603453777594175500187360389116729240, 7)
- (7, 32670510020758816978083085130507043184471273380659243275938904335757337482424)

### 4. **Fermat Structure Impact**
The factorization creates:
- Sub-tori with different radii
- Natural separation of the key space
- Potential for "divide and conquer" attacks

### 5. **Transform Effectiveness**
Best performing transforms:
- `add_n/256`: Adding n/256 to keys
- `inverse_1/k`: Multiplicative inverse
- `mirror_n-k`: Reflection transform
- `through_cosets`: Moving through coset structure

## Security Implications

1. **Hidden Symmetries**: The torus structure reveals symmetries not apparent in linear analysis
2. **Optimal Attack Paths**: Geodesics provide mathematically optimal routes through key space
3. **Reduced Search Space**: Fermat structure potentially allows factorization attacks
4. **Predictable Patterns**: Isogenies and cycles create predictable key relationships

## Running the Analysis

To regenerate these visualizations:

```bash
# Run complete analysis
python ecc_torus_complete_analysis.py
```

All output will be saved to the `torus/` folder.

## Requirements

- Python 3.7+
- numpy, matplotlib, scikit-learn
- ecdsa, umap-learn
- scipy, seaborn

## Interpretation Warning

While these visualizations reveal interesting mathematical structures, they don't necessarily indicate practical vulnerabilities in Bitcoin. The security of secp256k1 relies on the discrete logarithm problem remaining hard, even with these geometric insights.
