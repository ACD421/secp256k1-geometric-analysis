#!/usr/bin/env python3
"""
Deep Orbit Structure Analysis - Random Keys Only
Discovers true orbit sizes and visualizes on torus
"""

import numpy as np
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D
import os
from datetime import datetime
import random
from multiprocessing import Pool, cpu_count, freeze_support
import warnings
warnings.filterwarnings('ignore')

if __name__ == '__main__':
    freeze_support()

# secp256k1 parameters
N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F

# Try gmpy2 for speed
try:
    import gmpy2
    GMPY_AVAILABLE = True
    N_gmpy = gmpy2.mpz(N)
    ADD_N256 = gmpy2.mpz(N // 256)
    
    def add_n256(x):
        return int((gmpy2.mpz(x) + ADD_N256) % N_gmpy)
except:
    GMPY_AVAILABLE = False
    ADD_N256 = N // 256
    
    def add_n256(x):
        return (x + ADD_N256) % N

def key_to_torus_coords(key, R=3.0, r=1.0):
    """Map key to torus coordinates"""
    theta = (key % (N // 256)) / (N // 256) * 2 * np.pi
    phi = ((key // (N // 256)) % 256) / 256 * 2 * np.pi
    
    x = (R + r * np.cos(phi)) * np.cos(theta)
    y = (R + r * np.cos(phi)) * np.sin(theta)
    z = r * np.sin(phi)
    
    return x, y, z, theta, phi

def trace_full_orbit(start_key, max_steps=100000):
    """Trace orbit until it closes or hits max_steps"""
    orbit = []
    seen = {}
    current = start_key
    
    for step in range(max_steps):
        if current in seen:
            # Found cycle!
            cycle_start = seen[current]
            return {
                'start_key': start_key,
                'orbit_length': step,
                'cycle_start': cycle_start,
                'cycle_length': step - cycle_start,
                'path': orbit,
                'closed': True,
                'spiral_winds': count_spiral_winds(orbit)
            }
        
        seen[current] = step
        orbit.append(current)
        current = add_n256(current)
        
        # Early termination checks
        if step > 0 and step % 10000 == 0:
            print(f"   Still tracing... step {step}")
    
    return {
        'start_key': start_key,
        'orbit_length': max_steps,
        'cycle_start': -1,
        'cycle_length': -1,
        'path': orbit,
        'closed': False,
        'spiral_winds': count_spiral_winds(orbit)
    }

def count_spiral_winds(orbit):
    """Count how many times the orbit winds around the torus"""
    if len(orbit) < 3:
        return 0
    
    # Track theta and phi for winding
    theta_winds = 0
    phi_winds = 0
    
    prev_theta = (orbit[0] % (N // 256)) / (N // 256) * 2 * np.pi
    prev_phi = ((orbit[0] // (N // 256)) % 256) / 256 * 2 * np.pi
    
    theta_accumulator = 0
    phi_accumulator = 0
    
    for key in orbit[1:]:
        theta = (key % (N // 256)) / (N // 256) * 2 * np.pi
        phi = ((key // (N // 256)) % 256) / 256 * 2 * np.pi
        
        # Calculate angular change
        dtheta = theta - prev_theta
        dphi = phi - prev_phi
        
        # Handle wraparound
        if dtheta > np.pi:
            dtheta -= 2 * np.pi
        elif dtheta < -np.pi:
            dtheta += 2 * np.pi
            
        if dphi > np.pi:
            dphi -= 2 * np.pi
        elif dphi < -np.pi:
            dphi += 2 * np.pi
        
        theta_accumulator += dtheta
        phi_accumulator += dphi
        
        prev_theta = theta
        prev_phi = phi
    
    theta_winds = int(abs(theta_accumulator) / (2 * np.pi))
    phi_winds = int(abs(phi_accumulator) / (2 * np.pi))
    
    return {'theta_winds': theta_winds, 'phi_winds': phi_winds}

def analyze_orbit_worker(key):
    """Worker function for parallel orbit analysis"""
    print(f"🔄 Analyzing orbit for key {key:064x}")
    result = trace_full_orbit(key, max_steps=50000)
    
    if result['closed']:
        print(f"   ✅ Closed orbit: length={result['orbit_length']}, cycle={result['cycle_length']}")
    else:
        print(f"   ❌ Orbit didn't close in 50000 steps")
    
    return result

def visualize_orbits_on_torus(orbit_results, output_dir):
    """Create comprehensive torus visualizations"""
    fig = plt.figure(figsize=(20, 15))
    
    # 1. 3D Torus with sample orbits
    ax1 = fig.add_subplot(2, 3, 1, projection='3d')
    
    # Draw torus surface
    u = np.linspace(0, 2 * np.pi, 50)
    v = np.linspace(0, 2 * np.pi, 50)
    U, V = np.meshgrid(u, v)
    
    R, r = 3.0, 1.0
    X = (R + r * np.cos(V)) * np.cos(U)
    Y = (R + r * np.cos(V)) * np.sin(U)
    Z = r * np.sin(V)
    
    ax1.plot_surface(X, Y, Z, alpha=0.1, color='gray')
    
    # Plot first few orbits
    colors = plt.cm.rainbow(np.linspace(0, 1, min(5, len(orbit_results))))
    
    for i, (result, color) in enumerate(zip(orbit_results[:5], colors)):
        if len(result['path']) > 1000:
            # Sample points for visualization
            indices = np.linspace(0, len(result['path'])-1, 1000, dtype=int)
            path_sample = [result['path'][i] for i in indices]
        else:
            path_sample = result['path']
        
        # Convert to torus coordinates
        coords = [key_to_torus_coords(key) for key in path_sample]
        coords = np.array(coords)
        
        ax1.plot(coords[:, 0], coords[:, 1], coords[:, 2], 
                color=color, linewidth=1.5, alpha=0.7, 
                label=f"Orbit {i+1}: {result['cycle_length']} steps")
    
    ax1.set_title('Orbit Paths on Torus')
    ax1.legend()
    ax1.set_box_aspect([1,1,0.3])
    
    # 2. Theta-Phi projection (unwrapped torus)
    ax2 = fig.add_subplot(2, 3, 2)
    
    for i, result in enumerate(orbit_results[:5]):
        if len(result['path']) > 1000:
            indices = np.linspace(0, len(result['path'])-1, 1000, dtype=int)
            path_sample = [result['path'][i] for i in indices]
        else:
            path_sample = result['path']
        
        thetas = []
        phis = []
        
        for key in path_sample:
            _, _, _, theta, phi = key_to_torus_coords(key)
            thetas.append(theta)
            phis.append(phi)
        
        ax2.plot(thetas, phis, alpha=0.7, linewidth=1, 
                label=f"Winds: θ={result['spiral_winds']['theta_winds']}, φ={result['spiral_winds']['phi_winds']}")
    
    ax2.set_xlabel('θ (major angle)')
    ax2.set_ylabel('φ (minor angle)')
    ax2.set_title('Orbits in Angular Space')
    ax2.legend()
    ax2.grid(True, alpha=0.3)
    
    # 3. Orbit length distribution
    ax3 = fig.add_subplot(2, 3, 3)
    
    cycle_lengths = [r['cycle_length'] for r in orbit_results if r['closed']]
    
    if cycle_lengths:
        ax3.hist(cycle_lengths, bins=50, edgecolor='black')
        ax3.axvline(x=np.mean(cycle_lengths), color='red', 
                   linestyle='--', label=f'Mean: {np.mean(cycle_lengths):.0f}')
        ax3.axvline(x=256, color='green', linestyle='--', label='Expected: 256')
    
    ax3.set_xlabel('Cycle length')
    ax3.set_ylabel('Count')
    ax3.set_title('True Orbit Sizes')
    ax3.legend()
    ax3.set_yscale('log')
    
    # 4. Winding number analysis
    ax4 = fig.add_subplot(2, 3, 4)
    
    theta_winds = [r['spiral_winds']['theta_winds'] for r in orbit_results if r['closed']]
    phi_winds = [r['spiral_winds']['phi_winds'] for r in orbit_results if r['closed']]
    
    if theta_winds and phi_winds:
        ax4.scatter(theta_winds, phi_winds, alpha=0.6, s=50)
        ax4.set_xlabel('θ winding number')
        ax4.set_ylabel('φ winding number')
        ax4.set_title('Spiral Structure (Winding Numbers)')
        ax4.grid(True, alpha=0.3)
        
        # Add diagonal lines
        max_wind = max(max(theta_winds), max(phi_winds))
        ax4.plot([0, max_wind], [0, max_wind], 'k--', alpha=0.3, label='1:1')
        ax4.legend()
    
    # 5. Phase space density
    ax5 = fig.add_subplot(2, 3, 5)
    
    # Create density map of where orbits spend time
    density_map = np.zeros((50, 50))
    
    for result in orbit_results[:10]:  # First 10 orbits
        for key in result['path'][::100]:  # Sample every 100th point
            theta_idx = int((key % (N // 256)) / (N // 256) * 49)
            phi_idx = int(((key // (N // 256)) % 256) / 256 * 49)
            density_map[phi_idx, theta_idx] += 1
    
    im5 = ax5.imshow(density_map, cmap='hot', origin='lower', aspect='equal',
                     extent=[0, 2*np.pi, 0, 2*np.pi])
    ax5.set_xlabel('θ')
    ax5.set_ylabel('φ')
    ax5.set_title('Orbit Density on Torus')
    plt.colorbar(im5, ax=ax5)
    
    # 6. Orbit classification
    ax6 = fig.add_subplot(2, 3, 6)
    
    # Classify orbits by their properties
    orbit_types = {
        'simple': [],     # Low winding numbers
        'spiral': [],     # High winding in one direction
        'complex': [],    # High winding in both
        'incomplete': []  # Didn't close
    }
    
    for r in orbit_results:
        if not r['closed']:
            orbit_types['incomplete'].append(r['cycle_length'])
        else:
            theta_w = r['spiral_winds']['theta_winds']
            phi_w = r['spiral_winds']['phi_winds']
            
            if theta_w <= 1 and phi_w <= 1:
                orbit_types['simple'].append(r['cycle_length'])
            elif (theta_w > 5 and phi_w <= 1) or (phi_w > 5 and theta_w <= 1):
                orbit_types['spiral'].append(r['cycle_length'])
            else:
                orbit_types['complex'].append(r['cycle_length'])
    
    # Bar chart of orbit types
    types = list(orbit_types.keys())
    counts = [len(orbit_types[t]) for t in types]
    
    ax6.bar(types, counts)
    ax6.set_xlabel('Orbit type')
    ax6.set_ylabel('Count')
    ax6.set_title('Orbit Classification')
    
    # Add average cycle length as text
    for i, (t, c) in enumerate(zip(types, counts)):
        if c > 0 and t != 'incomplete':
            avg = np.mean(orbit_types[t])
            ax6.text(i, c + 0.5, f'μ={avg:.0f}', ha='center')
    
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, 'orbit_torus_analysis.png'), 
                dpi=300, bbox_inches='tight')
    plt.close()
    
    print("💾 Saved: orbit_torus_analysis.png")

def main():
    print("🌌 DEEP ORBIT STRUCTURE ANALYSIS")
    print("=" * 60)
    print("Focusing on RANDOM keys only to discover true orbit nature")
    
    # Setup
    output_dir = f"orbit_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    os.makedirs(output_dir, exist_ok=True)
    print(f"📁 Output directory: {output_dir}")
    
    # CPU detection
    n_workers = min(10, cpu_count() - 2)  # Limit workers since orbits can be long
    print(f"⚡ Using {n_workers} workers")
    
    # Generate random keys
    n_keys = 50  # Fewer keys but trace them fully
    random_keys = [random.randint(1, N-1) for _ in range(n_keys)]
    
    print(f"\n🎲 Analyzing {n_keys} random keys...")
    print("⏳ This may take a while as we trace full orbits...")
    
    # Parallel orbit analysis
    with Pool(processes=n_workers) as pool:
        orbit_results = pool.map(analyze_orbit_worker, random_keys)
    
    # Analyze results
    closed_orbits = [r for r in orbit_results if r['closed']]
    open_orbits = [r for r in orbit_results if not r['closed']]
    
    print(f"\n📊 ORBIT ANALYSIS COMPLETE:")
    print(f"   - Closed orbits: {len(closed_orbits)}/{len(orbit_results)}")
    print(f"   - Open orbits: {len(open_orbits)}")
    
    if closed_orbits:
        cycle_lengths = [r['cycle_length'] for r in closed_orbits]
        print(f"\n📈 CYCLE LENGTH STATISTICS:")
        print(f"   - Minimum: {min(cycle_lengths)}")
        print(f"   - Maximum: {max(cycle_lengths)}")
        print(f"   - Average: {np.mean(cycle_lengths):.1f}")
        print(f"   - Median: {np.median(cycle_lengths):.1f}")
        
        # Check for common divisors
        from math import gcd
        from functools import reduce
        common_gcd = reduce(gcd, cycle_lengths)
        print(f"   - GCD of all cycles: {common_gcd}")
        
        # Winding analysis
        theta_winds = [r['spiral_winds']['theta_winds'] for r in closed_orbits]
        phi_winds = [r['spiral_winds']['phi_winds'] for r in closed_orbits]
        
        print(f"\n🌀 SPIRAL STRUCTURE:")
        print(f"   - Max θ winds: {max(theta_winds) if theta_winds else 0}")
        print(f"   - Max φ winds: {max(phi_winds) if phi_winds else 0}")
        print(f"   - Average θ winds: {np.mean(theta_winds) if theta_winds else 0:.1f}")
        print(f"   - Average φ winds: {np.mean(phi_winds) if phi_winds else 0:.1f}")
    
    # Create visualizations
    print("\n🎨 Creating visualizations...")
    visualize_orbits_on_torus(orbit_results, output_dir)
    
    # Generate detailed report
    report = f"""# DEEP ORBIT STRUCTURE REPORT
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## SUMMARY:
- Keys analyzed: {len(orbit_results)}
- Closed orbits found: {len(closed_orbits)}
- Open orbits (>50k steps): {len(open_orbits)}

## ORBIT STATISTICS:
"""
    
    if closed_orbits:
        cycle_lengths = [r['cycle_length'] for r in closed_orbits]
        report += f"""
- Minimum cycle: {min(cycle_lengths)} steps
- Maximum cycle: {max(cycle_lengths)} steps  
- Average cycle: {np.mean(cycle_lengths):.1f} steps
- Median cycle: {np.median(cycle_lengths):.1f} steps
- Standard deviation: {np.std(cycle_lengths):.1f}

## GEOMETRIC STRUCTURE:
- Common GCD: {reduce(gcd, cycle_lengths)}
- Unique cycle lengths: {len(set(cycle_lengths))}

## SPIRAL ANALYSIS:
- Keys that spiral in θ: {sum(1 for r in closed_orbits if r['spiral_winds']['theta_winds'] > 1)}
- Keys that spiral in φ: {sum(1 for r in closed_orbits if r['spiral_winds']['phi_winds'] > 1)}
- Keys with complex spirals: {sum(1 for r in closed_orbits if r['spiral_winds']['theta_winds'] > 1 and r['spiral_winds']['phi_winds'] > 1)}

## KEY FINDINGS:
"""
        
        # Analyze patterns
        if all(cl % 256 == 0 for cl in cycle_lengths):
            report += "- ✅ All cycles are multiples of 256!\n"
        elif all(cl % 128 == 0 for cl in cycle_lengths):
            report += "- ✅ All cycles are multiples of 128!\n"
        else:
            report += f"- ⚠️  Cycles don't follow simple n/256 pattern\n"
        
        avg_cycle = np.mean(cycle_lengths)
        if avg_cycle > 10000:
            report += "- 🌀 Very long orbits suggest complex spiral structure\n"
        elif avg_cycle > 1000:
            report += "- 🔄 Medium orbits suggest multi-loop structure\n"
        else:
            report += "- ⭕ Short orbits suggest simple cyclic structure\n"
    
    with open(os.path.join(output_dir, 'orbit_report.txt'), 'w') as f:
        f.write(report)
    
    print(f"\n📄 Report saved to {output_dir}/orbit_report.txt")
    print("\n✅ Analysis complete! Check visualizations for orbit structure.")

if __name__ == '__main__':
    main()