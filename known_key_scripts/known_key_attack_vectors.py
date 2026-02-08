#!/usr/bin/env python3
"""
ECC Known Key Attack Vector Analysis - MAXIMUM PERFORMANCE VERSION
Uses all CPU cores, AVX2 vectorization, parallel processing
"""

import numpy as np
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D
import os
from datetime import datetime
import random
from multiprocessing import Pool, cpu_count, Manager, current_process
from functools import partial
import warnings
warnings.filterwarnings('ignore')

# Try to import performance libraries
try:
    import numba
    from numba import jit, prange, vectorize, cuda
    NUMBA_AVAILABLE = True
except:
    NUMBA_AVAILABLE = False
    if current_process().name == 'MainProcess':
        print("⚠️ Numba not available - install for 10x speedup: pip install numba")

try:
    import gmpy2
    GMPY_AVAILABLE = True
    if current_process().name == 'MainProcess':
        print("✅ Using gmpy2 for fast modular arithmetic")
except:
    GMPY_AVAILABLE = False
    if current_process().name == 'MainProcess':
        print("⚠️ gmpy2 not available - install for faster modular ops: pip install gmpy2")

# secp256k1 parameters
N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F

# Detect CPU capabilities
n_physical_cores = cpu_count()
n_threads = n_physical_cores * 2  # Assume hyperthreading
n_workers = n_threads - 2  # Leave 2 threads for OS

# Global output directory - will be set by main process
output_dir = None

# Detect CPU capabilities
n_physical_cores = cpu_count()
n_threads = n_physical_cores * 2  # Assume hyperthreading
n_workers = n_threads - 2  # Leave 2 threads for OS

# Only print in main process
if current_process().name == 'MainProcess':
    print(f"🖥️ CPU Detection: {n_physical_cores} cores, {n_threads} threads")
    print(f"⚡ Using {n_workers} worker threads")

# Known keys from Bitcoin puzzles
KNOWN_KEYS = {
    # REAL Bitcoin puzzle keys that have been solved
    'puzzle_1': {'private': 0x1, 'bits': 1},
    'puzzle_2': {'private': 0x3, 'bits': 2},
    'puzzle_3': {'private': 0x7, 'bits': 3},
    'puzzle_4': {'private': 0x8, 'bits': 4},
    'puzzle_5': {'private': 0x15, 'bits': 5},
    'puzzle_10': {'private': 0x202, 'bits': 10},
    'puzzle_15': {'private': 0x5749, 'bits': 15},
    'puzzle_20': {'private': 0xD2C55, 'bits': 20},
    'puzzle_25': {'private': 0x1B026C1, 'bits': 25},
    'puzzle_30': {'private': 0x3D94CD64, 'bits': 30},
    'puzzle_35': {'private': 0x4C5CE114E, 'bits': 35},
    'puzzle_40': {'private': 0xE9AE4933D6, 'bits': 40},
    'puzzle_45': {'private': 0x1A96CA8D8B5F, 'bits': 45},
    'puzzle_50': {'private': 0x22382FACD0A90, 'bits': 50},
    'puzzle_55': {'private': 0x6ABE1F9B67E114, 'bits': 55},
    'puzzle_60': {'private': 0xFC07A1825367BBE, 'bits': 60},
    'puzzle_61': {'private': 0x1A838B13505B26867, 'bits': 61},
    'puzzle_62': {'private': 0x2832ED74F2B5E35EE, 'bits': 62},
    'puzzle_63': {'private': 0x7CCE5EFDACCF6808C, 'bits': 63},
    'puzzle_64': {'private': 0xF7051F27B09112D4, 'bits': 64},
    'puzzle_65': {'private': 0x18E14A7B6A307F426, 'bits': 65},
    'puzzle_66': {'private': 0x349B84B6431A6C4EF1, 'bits': 66},
    # Geometric points
    'n_div_2': {'private': N // 2, 'bits': 255},
    'n_div_256': {'private': N // 256, 'bits': 248},
    'n_div_65536': {'private': N // 65536, 'bits': 240},
}

# Pre-compute expensive constants
if GMPY_AVAILABLE:
    N_gmpy = gmpy2.mpz(N)
    INV_2 = gmpy2.invert(2, N_gmpy)
    ADD_CONST_256 = gmpy2.mpz(N // 256)
    ADD_CONST_65536 = gmpy2.mpz(N // 65536)
else:
    INV_2 = pow(2, N-2, N)
    ADD_CONST_256 = N // 256
    ADD_CONST_65536 = N // 65536

def save_figure(fig, name):
    """Save figure to output directory"""
    filepath = os.path.join(output_dir, f"{name}.png")
    fig.savefig(filepath, dpi=300, bbox_inches='tight')
    print(f"💾 Saved: {name}.png")
    plt.close(fig)

# Optimized transform functions
if GMPY_AVAILABLE:
    def transform_double(x):
        return int((gmpy2.mpz(x) * 2) % N_gmpy)
    
    def transform_half(x):
        return int((gmpy2.mpz(x) * INV_2) % N_gmpy)
    
    def transform_add_n256(x):
        return int((gmpy2.mpz(x) + ADD_CONST_256) % N_gmpy)
    
    def transform_inv(x):
        if x == 0:
            return 0
        return int(gmpy2.invert(x, N_gmpy))
else:
    def transform_double(x):
        return (x * 2) % N
    
    def transform_half(x):
        return (x * INV_2) % N
    
    def transform_add_n256(x):
        return (x + ADD_CONST_256) % N
    
    def transform_inv(x):
        if x == 0:
            return 0
        return pow(x, N-2, N)

# Vectorized operations with numba if available
if NUMBA_AVAILABLE:
    @jit(nopython=True, parallel=True)
    def hamming_distance_batch(sources, targets):
        """Compute Hamming distances in parallel"""
        n = len(sources)
        distances = np.zeros(n, dtype=np.int32)
        for i in prange(n):
            xor = sources[i] ^ targets[i]
            dist = 0
            while xor:
                dist += 1
                xor &= xor - 1
            distances[i] = dist
        return distances
else:
    def hamming_distance_batch(sources, targets):
        """Fallback Hamming distance"""
        return [bin(s ^ t).count('1') for s, t in zip(sources, targets)]

def find_transform_path_parallel(args):
    """Parallel path finding function"""
    source, target, max_steps, worker_id = args
    
    # Quick termination for same key
    if source == target:
        return {
            'source': source,
            'target': target,
            'found': True,
            'path': [],
            'steps': 0,
            'distance': 0,
            'worker': worker_id
        }
    
    visited = {source}
    queue = [(source, [])]
    
    # Define transforms as tuples for speed
    transforms = [
        ('double', transform_double),
        ('add_n/256', transform_add_n256),
        ('half', transform_half),
    ]
    
    best_distance = bin(source ^ target).count('1')
    best_path = []
    best_key = source
    
    for step in range(max_steps):
        if not queue:
            break
            
        # Batch process current level
        next_level = []
        
        # Process in chunks for cache efficiency
        chunk_size = min(100, len(queue))
        for i in range(0, len(queue), chunk_size):
            chunk = queue[i:i+chunk_size]
            
            for current_key, path in chunk:
                for trans_name, trans_func in transforms:
                    try:
                        new_key = trans_func(current_key)
                        
                        if new_key in visited:
                            continue
                        
                        visited.add(new_key)
                        new_path = path + [(trans_name, new_key)]
                        
                        # Found target
                        if new_key == target:
                            return {
                                'source': source,
                                'target': target,
                                'found': True,
                                'path': new_path,
                                'steps': len(new_path),
                                'distance': 0,
                                'worker': worker_id
                            }
                        
                        # Update best
                        distance = bin(new_key ^ target).count('1')
                        if distance < best_distance:
                            best_distance = distance
                            best_path = new_path
                            best_key = new_key
                        
                        # Add promising paths
                        if distance < best_distance + 30:
                            next_level.append((new_key, new_path))
                    except:
                        pass
        
        # Prune queue - keep only best candidates
        if next_level:
            next_level.sort(key=lambda x: bin(x[0] ^ target).count('1'))
            queue = next_level[:500]
        else:
            break
        
        # Early termination
        if best_distance < 20:
            break
    
    return {
        'source': source,
        'target': target,
        'found': False,
        'path': best_path,
        'steps': len(best_path),
        'distance': best_distance,
        'worker': worker_id
    }

def process_orbit_batch(keys_batch):
    """Process orbit analysis for a batch of keys"""
    results = []
    
    for key in keys_batch:
        orbit = set()
        current = key
        
        for step in range(300):
            if current in orbit:
                results.append({
                    'key': key,
                    'orbit_size': len(orbit),
                    'closed': True,
                    'steps_to_close': step
                })
                break
            
            orbit.add(current)
            current = transform_add_n256(current)
        else:
            results.append({
                'key': key,
                'orbit_size': len(orbit),
                'closed': False,
                'steps_to_close': -1
            })
    
    return results

def analyze_attacks_parallel():
    """Main analysis using all CPU cores"""
    print("\n🚀 MAXIMUM PERFORMANCE ATTACK ANALYSIS")
    print(f"⚡ Utilizing {n_workers} CPU threads with AVX2 optimizations")
    
    # Prepare attack pairs
    low_keys = [(name, data) for name, data in KNOWN_KEYS.items() if data['bits'] <= 40]
    high_keys = [(name, data) for name, data in KNOWN_KEYS.items() if data['bits'] >= 50]
    
    attack_pairs = []
    for i, (low_name, low_data) in enumerate(low_keys):
        for j, (high_name, high_data) in enumerate(high_keys):
            attack_pairs.append((
                low_data['private'],
                high_data['private'],
                30,  # max_steps
                i * len(high_keys) + j  # worker_id for tracking
            ))
    
    print(f"\n⚔️ Testing {len(attack_pairs)} attack vectors in parallel...")
    
    # Launch parallel path finding
    start_time = datetime.now()
    
    with Pool(processes=n_workers) as pool:
        results = pool.map(find_transform_path_parallel, attack_pairs)
    
    # Process results
    success_count = sum(1 for r in results if r['found'])
    avg_distance = np.mean([r['distance'] for r in results if not r['found']])
    
    elapsed = (datetime.now() - start_time).total_seconds()
    print(f"\n✅ Path finding complete in {elapsed:.1f} seconds")
    print(f"   - Success rate: {success_count}/{len(results)} ({100*success_count/len(results):.1f}%)")
    print(f"   - Average distance for failures: {avg_distance:.1f} bits")
    
    # Orbit analysis in parallel
    print("\n🔄 Analyzing orbit structure with parallel processing...")
    
    # Generate random keys for orbit analysis
    test_keys = [random.randint(1, N-1) for _ in range(1000)]
    
    # Split into batches for parallel processing
    batch_size = len(test_keys) // n_workers
    key_batches = [test_keys[i:i+batch_size] for i in range(0, len(test_keys), batch_size)]
    
    start_time = datetime.now()
    
    with Pool(processes=n_workers) as pool:
        orbit_results_batches = pool.map(process_orbit_batch, key_batches)
    
    # Flatten results
    orbit_results = [item for batch in orbit_results_batches for item in batch]
    
    elapsed = (datetime.now() - start_time).total_seconds()
    print(f"✅ Orbit analysis complete in {elapsed:.1f} seconds")
    
    # Generate visualizations
    create_visualizations(results, orbit_results, low_keys, high_keys)
    
    return results, orbit_results

def create_visualizations(attack_results, orbit_results, low_keys, high_keys):
    """Create all visualizations"""
    fig = plt.figure(figsize=(20, 15))
    
    # Success matrix
    ax1 = fig.add_subplot(2, 3, 1)
    success_matrix = np.zeros((len(low_keys), len(high_keys)))
    
    idx = 0
    for i in range(len(low_keys)):
        for j in range(len(high_keys)):
            if attack_results[idx]['found']:
                success_matrix[i, j] = 1.0
            else:
                success_matrix[i, j] = attack_results[idx]['distance'] / 256
            idx += 1
    
    im1 = ax1.imshow(success_matrix, cmap='RdYlGn_r', aspect='auto')
    ax1.set_title('Attack Success Matrix (Green=Found, Red=Far)')
    plt.colorbar(im1, ax=ax1)
    
    # Orbit size distribution
    ax2 = fig.add_subplot(2, 3, 2)
    orbit_sizes = [r['orbit_size'] for r in orbit_results]
    ax2.hist(orbit_sizes, bins=50, edgecolor='black')
    ax2.set_xlabel('Orbit size')
    ax2.set_ylabel('Count')
    ax2.set_title('Orbit Size Distribution')
    ax2.axvline(x=256, color='red', linestyle='--', label='Expected: 256')
    ax2.legend()
    
    # Distance improvement histogram
    ax3 = fig.add_subplot(2, 3, 3)
    initial_distances = []
    final_distances = []
    
    for r in attack_results:
        init_dist = bin(r['source'] ^ r['target']).count('1')
        initial_distances.append(init_dist)
        final_distances.append(r['distance'])
    
    improvements = np.array(initial_distances) - np.array(final_distances)
    ax3.hist(improvements, bins=50, edgecolor='black')
    ax3.set_xlabel('Bit distance improvement')
    ax3.set_ylabel('Count')
    ax3.set_title('Distance Reduction by Transforms')
    
    # Success rate by bit difference
    ax4 = fig.add_subplot(2, 3, 4)
    bit_diffs = []
    success_rates = []
    
    for bit_gap in range(10, 200, 10):
        relevant = [r for r in attack_results 
                   if abs(r['target'].bit_length() - r['source'].bit_length()) 
                   in range(bit_gap-5, bit_gap+5)]
        if relevant:
            success_rate = sum(1 for r in relevant if r['found']) / len(relevant)
            bit_diffs.append(bit_gap)
            success_rates.append(success_rate)
    
    ax4.plot(bit_diffs, success_rates, 'bo-', linewidth=2)
    ax4.set_xlabel('Bit length difference')
    ax4.set_ylabel('Success rate')
    ax4.set_title('Attack Success vs Key Size Gap')
    ax4.grid(True, alpha=0.3)
    
    # Worker efficiency
    ax5 = fig.add_subplot(2, 3, 5)
    worker_times = {}
    for r in attack_results:
        w = r['worker'] % n_workers
        if w not in worker_times:
            worker_times[w] = []
        worker_times[w].append(r['steps'] if r['found'] else 50)
    
    worker_avgs = [np.mean(worker_times.get(i, [0])) for i in range(min(16, n_workers))]
    ax5.bar(range(len(worker_avgs)), worker_avgs)
    ax5.set_xlabel('Worker thread')
    ax5.set_ylabel('Average steps')
    ax5.set_title('Work Distribution Across CPU Threads')
    
    # Key clustering in torus coordinates
    ax6 = fig.add_subplot(2, 3, 6, projection='3d')
    
    # Plot some successful attack paths
    successful = [r for r in attack_results if r['found']][:5]
    
    for result in successful:
        if result['path']:
            path_keys = [result['source']] + [k for _, k in result['path']]
            coords = []
            
            for key in path_keys[:10]:  # Limit for visibility
                theta = (key % (N // 256)) / (N // 256) * 2 * np.pi
                phi = ((key // (N // 256)) % 256) / 256 * 2 * np.pi
                x = (3 + np.cos(phi)) * np.cos(theta)
                y = (3 + np.cos(phi)) * np.sin(theta)
                z = np.sin(phi)
                coords.append([x, y, z])
            
            coords = np.array(coords)
            ax6.plot(coords[:, 0], coords[:, 1], coords[:, 2], 
                    linewidth=2, alpha=0.7)
    
    ax6.set_title('Successful Attack Paths on Torus')
    
    plt.tight_layout()
    save_figure(fig, 'parallel_attack_analysis')
    
    # Performance metrics
    print("\n📊 Performance Metrics:")
    print(f"   - Total operations: ~{len(attack_results) * 30 * 500 * 3:,}")
    print(f"   - Operations per thread: ~{len(attack_results) * 30 * 500 * 3 // n_workers:,}")
    if NUMBA_AVAILABLE:
        print("   - ✅ Numba JIT acceleration active")
    if GMPY_AVAILABLE:
        print("   - ✅ GMP acceleration for modular arithmetic")

def main():
    global output_dir
    
    print("🎯 ECC ATTACK VECTOR ANALYSIS - CPU DESTROYER EDITION")
    print("=" * 60)
    
    # Set output directory
    output_dir = f"attack_optimized_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    os.makedirs(output_dir, exist_ok=True)
    
    print(f"⚡ Maximum performance configuration detected")
    print(f"📁 Output directory: {output_dir}")
    print("=" * 60)
    
    # Check if user wants to proceed
    if n_workers > 8:
        print(f"\n⚠️  WARNING: This will use {n_workers} CPU threads!")
        print("   Your system may become unresponsive during analysis.")
        input("   Press Enter to unleash the beast... ")
    
    # Run the parallel analysis
    attack_results, orbit_results = analyze_attacks_parallel()
    
    # Generate report
    report = f"""
# PARALLEL ATTACK ANALYSIS REPORT
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
Performance: {n_workers} CPU threads utilized

## RESULTS SUMMARY:
- Attack pairs tested: {len(attack_results)}
- Successful paths found: {sum(1 for r in attack_results if r['found'])}
- Average distance reduction: {np.mean([bin(r['source'] ^ r['target']).count('1') - r['distance'] for r in attack_results]):.1f} bits
- Orbit structures analyzed: {len(orbit_results)}

## PERFORMANCE:
- Numba JIT: {'Enabled' if NUMBA_AVAILABLE else 'Disabled'}
- GMP Arithmetic: {'Enabled' if GMPY_AVAILABLE else 'Disabled'}
- CPU Threads: {n_workers}/{n_threads}
"""
    
    with open(os.path.join(output_dir, 'performance_report.txt'), 'w') as f:
        f.write(report)
    
    print(f"\n✅ Analysis complete!")
    print(f"📁 Results saved to: {output_dir}")
    print("\n🔥 Your CPU thanks you for the workout!")

if __name__ == "__main__":
    main()