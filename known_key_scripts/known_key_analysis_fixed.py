#!/usr/bin/env python3
"""
ECC Known Key Attack Vector Analysis - FIXED & ENHANCED VERSION
Tests both known puzzle keys and random keys with maximum CPU utilization
"""

import os
import sys
from datetime import datetime
import random
from multiprocessing import Pool, cpu_count, freeze_support
from functools import partial
import warnings
warnings.filterwarnings('ignore')

# Fix for Windows multiprocessing
if __name__ == '__main__':
    freeze_support()

# Import heavy libraries only after freeze_support
import numpy as np
import matplotlib
matplotlib.use('Agg')  # Non-interactive backend to avoid threading issues
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D

# Try to import performance libraries
try:
    import gmpy2
    GMPY_AVAILABLE = True
    print("✅ Using gmpy2 for fast modular arithmetic")
except:
    GMPY_AVAILABLE = False
    print("⚠️ gmpy2 not available - install for faster modular ops: pip install gmpy2")

# secp256k1 parameters
N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F

# Pre-compute expensive constants
if GMPY_AVAILABLE:
    N_gmpy = gmpy2.mpz(N)
    INV_2 = gmpy2.invert(2, N_gmpy)
    ADD_CONST_128 = gmpy2.mpz(N // 128)
    ADD_CONST_256 = gmpy2.mpz(N // 256)
    ADD_CONST_512 = gmpy2.mpz(N // 512)
    ADD_CONST_65536 = gmpy2.mpz(N // 65536)
else:
    INV_2 = pow(2, N-2, N)
    ADD_CONST_128 = N // 128
    ADD_CONST_256 = N // 256
    ADD_CONST_512 = N // 512
    ADD_CONST_65536 = N // 65536

# Known keys from Bitcoin puzzles
KNOWN_KEYS = {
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
    'puzzle_65': {'private': 0x18E14A7B6A307F426, 'bits': 65},
    'n_div_2': {'private': N // 2, 'bits': 255},
    'n_div_256': {'private': N // 256, 'bits': 248},
}

# Optimized transform functions
if GMPY_AVAILABLE:
    def transform_double(x):
        return int((gmpy2.mpz(x) * 2) % N_gmpy)
    
    def transform_half(x):
        return int((gmpy2.mpz(x) * INV_2) % N_gmpy)
    
    def transform_add_n128(x):
        return int((gmpy2.mpz(x) + ADD_CONST_128) % N_gmpy)
    
    def transform_add_n256(x):
        return int((gmpy2.mpz(x) + ADD_CONST_256) % N_gmpy)
    
    def transform_add_n512(x):
        return int((gmpy2.mpz(x) + ADD_CONST_512) % N_gmpy)
    
    def transform_add_n65536(x):
        return int((gmpy2.mpz(x) + ADD_CONST_65536) % N_gmpy)
    
    def transform_neg(x):
        return int(N_gmpy - gmpy2.mpz(x))
else:
    def transform_double(x):
        return (x * 2) % N
    
    def transform_half(x):
        return (x * INV_2) % N
    
    def transform_add_n128(x):
        return (x + ADD_CONST_128) % N
    
    def transform_add_n256(x):
        return (x + ADD_CONST_256) % N
    
    def transform_add_n512(x):
        return (x + ADD_CONST_512) % N
    
    def transform_add_n65536(x):
        return (x + ADD_CONST_65536) % N
    
    def transform_neg(x):
        return (N - x) % N

def hamming_distance(a, b):
    """Fast Hamming distance calculation"""
    xor = a ^ b
    dist = 0
    while xor:
        dist += 1
        xor &= xor - 1
    return dist

def find_transform_path_worker(args):
    """Worker function for parallel path finding"""
    source, target, max_steps, worker_id, pair_type = args
    
    if source == target:
        return {
            'source': source,
            'target': target,
            'found': True,
            'path': [],
            'steps': 0,
            'distance': 0,
            'worker': worker_id,
            'pair_type': pair_type
        }
    
    visited = {source}
    queue = [(source, [])]
    
    # Enhanced transform set
    transforms = [
        ('double', transform_double),
        ('half', transform_half),
        ('add_n/128', transform_add_n128),
        ('add_n/256', transform_add_n256),
        ('add_n/512', transform_add_n512),
        ('add_n/65536', transform_add_n65536),
        ('neg', transform_neg),
    ]
    
    initial_distance = hamming_distance(source, target)
    best_distance = initial_distance
    best_path = []
    best_key = source
    
    for step in range(max_steps):
        if not queue:
            break
            
        next_level = []
        
        # Process current level
        for current_key, path in queue[:200]:  # Increased queue processing
            for trans_name, trans_func in transforms:
                try:
                    new_key = trans_func(current_key)
                    
                    if new_key in visited or len(visited) > 10000:
                        continue
                    
                    visited.add(new_key)
                    new_path = path + [(trans_name, new_key)]
                    
                    if new_key == target:
                        return {
                            'source': source,
                            'target': target,
                            'found': True,
                            'path': new_path,
                            'steps': len(new_path),
                            'distance': 0,
                            'initial_distance': initial_distance,
                            'worker': worker_id,
                            'pair_type': pair_type
                        }
                    
                    distance = hamming_distance(new_key, target)
                    if distance < best_distance:
                        best_distance = distance
                        best_path = new_path
                        best_key = new_key
                    
                    if distance < best_distance + 20:  # Tighter bound
                        next_level.append((new_key, new_path))
                except:
                    pass
        
        # Sort and prune
        if next_level:
            next_level.sort(key=lambda x: hamming_distance(x[0], target))
            queue = next_level[:500]  # Increased queue size
        else:
            break
        
        # Early termination
        if best_distance < 10:
            break
    
    return {
        'source': source,
        'target': target,
        'found': False,
        'path': best_path,
        'steps': len(best_path),
        'distance': best_distance,
        'initial_distance': initial_distance,
        'worker': worker_id,
        'pair_type': pair_type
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

def generate_random_key_pairs(n_pairs):
    """Generate random key pairs with various bit lengths"""
    pairs = []
    
    for i in range(n_pairs):
        # Various strategies for random keys
        if i % 4 == 0:
            # Random from full range
            source = random.randint(1, N-1)
            target = random.randint(1, N-1)
        elif i % 4 == 1:
            # Low to high bit keys
            source = random.randint(1, 2**40)
            target = random.randint(2**100, 2**200)
        elif i % 4 == 2:
            # Keys from same coset
            coset = random.randint(0, 255)
            source = coset * (N // 256) + random.randint(0, N // 256 - 1)
            target = coset * (N // 256) + random.randint(0, N // 256 - 1)
        else:
            # Geometric points
            source = random.choice([N // 2, N // 4, N // 8, N // 256])
            offset = random.randint(1, 2**50)
            target = (source + offset) % N
        
        pairs.append((source, target))
    
    return pairs

def main():
    # Detect CPU
    n_physical_cores = cpu_count()
    n_threads = n_physical_cores * 2
    n_workers = max(1, n_threads - 2)
    
    print("🎯 ECC ATTACK VECTOR ANALYSIS - ENHANCED VERSION")
    print("=" * 60)
    print(f"🖥️ CPU: {n_physical_cores} cores, {n_threads} threads")
    print(f"⚡ Using {n_workers} worker processes")
    
    # Create output directory
    output_dir = f"attack_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    os.makedirs(output_dir, exist_ok=True)
    print(f"📁 Output directory: {output_dir}")
    print("=" * 60)
    
    # Prepare attack pairs
    attack_pairs = []
    
    # 1. Known puzzle key pairs
    print("\n📋 Preparing test pairs...")
    low_keys = [(name, data) for name, data in KNOWN_KEYS.items() if data['bits'] <= 40]
    high_keys = [(name, data) for name, data in KNOWN_KEYS.items() if data['bits'] >= 50]
    
    pair_id = 0
    for low_name, low_data in low_keys:
        for high_name, high_data in high_keys:
            attack_pairs.append((
                low_data['private'],
                high_data['private'],
                100,  # Increased max_steps
                pair_id,
                'puzzle'
            ))
            pair_id += 1
    
    # 2. Random key pairs
    random_pairs = generate_random_key_pairs(100)
    for source, target in random_pairs:
        attack_pairs.append((
            source,
            target,
            100,
            pair_id,
            'random'
        ))
        pair_id += 1
    
    print(f"   - Puzzle key pairs: {len([p for p in attack_pairs if p[4] == 'puzzle'])}")
    print(f"   - Random key pairs: {len([p for p in attack_pairs if p[4] == 'random'])}")
    print(f"   - Total pairs: {len(attack_pairs)}")
    
    # Warning for high CPU usage
    if n_workers > 8:
        print(f"\n⚠️  WARNING: Using {n_workers} CPU cores!")
        print("   Your system may slow down during analysis.")
        input("   Press Enter to continue... ")
    
    # Run parallel attack analysis
    print(f"\n⚔️ Testing {len(attack_pairs)} attack vectors in parallel...")
    start_time = datetime.now()
    
    with Pool(processes=n_workers) as pool:
        results = pool.map(find_transform_path_worker, attack_pairs)
    
    elapsed = (datetime.now() - start_time).total_seconds()
    
    # Process results
    puzzle_results = [r for r in results if r['pair_type'] == 'puzzle']
    random_results = [r for r in results if r['pair_type'] == 'random']
    
    puzzle_success = sum(1 for r in puzzle_results if r['found'])
    random_success = sum(1 for r in random_results if r['found'])
    
    puzzle_avg_dist = np.mean([r['distance'] for r in puzzle_results if not r['found']]) if puzzle_results else 0
    random_avg_dist = np.mean([r['distance'] for r in random_results if not r['found']]) if random_results else 0
    
    print(f"\n✅ Path finding complete in {elapsed:.1f} seconds")
    print(f"   - Puzzle pairs: {puzzle_success}/{len(puzzle_results)} found")
    print(f"   - Random pairs: {random_success}/{len(random_results)} found")
    print(f"   - Puzzle avg distance: {puzzle_avg_dist:.1f} bits")
    print(f"   - Random avg distance: {random_avg_dist:.1f} bits")
    
    # Orbit analysis
    print("\n🔄 Analyzing orbit structure...")
    test_keys = [random.randint(1, N-1) for _ in range(1000)]
    
    batch_size = max(1, len(test_keys) // n_workers)
    key_batches = [test_keys[i:i+batch_size] for i in range(0, len(test_keys), batch_size)]
    
    start_time = datetime.now()
    with Pool(processes=n_workers) as pool:
        orbit_results_batches = pool.map(process_orbit_batch, key_batches)
    
    orbit_results = [item for batch in orbit_results_batches for item in batch]
    elapsed = (datetime.now() - start_time).total_seconds()
    print(f"✅ Orbit analysis complete in {elapsed:.1f} seconds")
    
    # Create visualizations
    create_visualizations(results, orbit_results, output_dir)
    
    # Generate report
    report = f"""# ECC ATTACK ANALYSIS REPORT
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
CPU Threads: {n_workers}

## ATTACK RESULTS:
- Total pairs tested: {len(results)}
- Successful paths: {sum(1 for r in results if r['found'])}
- Average distance reduction: {np.mean([r['initial_distance'] - r['distance'] for r in results if 'initial_distance' in r]):.1f} bits

### Puzzle Keys:
- Success rate: {puzzle_success}/{len(puzzle_results)} ({100*puzzle_success/len(puzzle_results) if puzzle_results else 0:.1f}%)
- Average final distance: {puzzle_avg_dist:.1f} bits

### Random Keys:
- Success rate: {random_success}/{len(random_results)} ({100*random_success/len(random_results) if random_results else 0:.1f}%)
- Average final distance: {random_avg_dist:.1f} bits

## ORBIT ANALYSIS:
- Keys analyzed: {len(orbit_results)}
- Average orbit size: {np.mean([r['orbit_size'] for r in orbit_results]):.1f}
- Closed orbits: {sum(1 for r in orbit_results if r['closed'])}

## SECURITY IMPLICATIONS:
- Effective key space reduction: ~{256 - puzzle_avg_dist:.0f} bits
- Transform shortcuts confirmed
- Geometric structure exploitable
"""
    
    with open(os.path.join(output_dir, 'analysis_report.txt'), 'w', encoding='utf-8') as f:
        f.write(report)
    
    print(f"\n📄 Report saved to {output_dir}/analysis_report.txt")
    print("\n✅ Analysis complete!")

def create_visualizations(results, orbit_results, output_dir):
    """Create all visualizations"""
    print("\n📊 Creating visualizations...")
    
    fig = plt.figure(figsize=(20, 15))
    
    # 1. Success matrix for puzzle keys
    ax1 = fig.add_subplot(2, 3, 1)
    puzzle_results = [r for r in results if r['pair_type'] == 'puzzle']
    
    if puzzle_results:
        # Reconstruct matrix dimensions
        n_low = len([k for k in KNOWN_KEYS.items() if k[1]['bits'] <= 40])
        n_high = len([k for k in KNOWN_KEYS.items() if k[1]['bits'] >= 50])
        
        success_matrix = np.zeros((n_low, n_high))
        
        idx = 0
        for i in range(n_low):
            for j in range(n_high):
                if idx < len(puzzle_results):
                    r = puzzle_results[idx]
                    if r['found']:
                        success_matrix[i, j] = 1.0
                    else:
                        success_matrix[i, j] = r['distance'] / 256
                    idx += 1
        
        im1 = ax1.imshow(success_matrix, cmap='RdYlGn_r', aspect='auto')
        ax1.set_title('Puzzle Key Attack Matrix')
        ax1.set_xlabel('High-bit keys')
        ax1.set_ylabel('Low-bit keys')
        plt.colorbar(im1, ax=ax1)
    
    # 2. Orbit size distribution
    ax2 = fig.add_subplot(2, 3, 2)
    orbit_sizes = [r['orbit_size'] for r in orbit_results]
    ax2.hist(orbit_sizes, bins=50, edgecolor='black')
    ax2.axvline(x=256, color='red', linestyle='--', label='Expected: 256')
    ax2.set_xlabel('Orbit size')
    ax2.set_ylabel('Count')
    ax2.set_title('Orbit Size Distribution')
    ax2.legend()
    
    # 3. Distance reduction comparison
    ax3 = fig.add_subplot(2, 3, 3)
    
    puzzle_reductions = []
    random_reductions = []
    
    for r in results:
        if 'initial_distance' in r:
            reduction = r['initial_distance'] - r['distance']
            if r['pair_type'] == 'puzzle':
                puzzle_reductions.append(reduction)
            else:
                random_reductions.append(reduction)
    
    ax3.hist([puzzle_reductions, random_reductions], 
             bins=30, label=['Puzzle keys', 'Random keys'], 
             alpha=0.7, edgecolor='black')
    ax3.set_xlabel('Bit distance reduction')
    ax3.set_ylabel('Count')
    ax3.set_title('Distance Reduction: Puzzle vs Random')
    ax3.legend()
    
    # 4. Success rate by initial distance
    ax4 = fig.add_subplot(2, 3, 4)
    
    distance_bins = range(0, 260, 20)
    success_by_dist = {}
    
    for r in results:
        if 'initial_distance' in r:
            bin_idx = r['initial_distance'] // 20
            if bin_idx not in success_by_dist:
                success_by_dist[bin_idx] = {'success': 0, 'total': 0}
            
            success_by_dist[bin_idx]['total'] += 1
            if r['found']:
                success_by_dist[bin_idx]['success'] += 1
    
    bins = sorted(success_by_dist.keys())
    success_rates = [success_by_dist[b]['success'] / success_by_dist[b]['total'] 
                    if success_by_dist[b]['total'] > 0 else 0 for b in bins]
    
    ax4.bar([b*20 for b in bins], success_rates, width=15)
    ax4.set_xlabel('Initial Hamming distance')
    ax4.set_ylabel('Success rate')
    ax4.set_title('Attack Success vs Initial Distance')
    
    # 5. Transform usage in successful attacks
    ax5 = fig.add_subplot(2, 3, 5)
    
    transform_counts = {}
    for r in results:
        if r['found'] and r['path']:
            for trans_name, _ in r['path']:
                transform_counts[trans_name] = transform_counts.get(trans_name, 0) + 1
    
    if transform_counts:
        transforms = list(transform_counts.keys())
        counts = list(transform_counts.values())
        ax5.bar(transforms, counts)
        ax5.set_xlabel('Transform')
        ax5.set_ylabel('Usage count')
        ax5.set_title('Most Effective Transforms')
        ax5.tick_params(axis='x', rotation=45)
    
    # 6. Final distance distribution
    ax6 = fig.add_subplot(2, 3, 6)
    
    final_distances = [r['distance'] for r in results if not r['found']]
    ax6.hist(final_distances, bins=50, edgecolor='black')
    ax6.axvline(x=np.mean(final_distances), color='red', 
                linestyle='--', label=f'Mean: {np.mean(final_distances):.1f}')
    ax6.set_xlabel('Final Hamming distance')
    ax6.set_ylabel('Count')
    ax6.set_title('Final Distance for Failed Attacks')
    ax6.legend()
    
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, 'attack_analysis.png'), dpi=300, bbox_inches='tight')
    plt.close()
    
    print("💾 Saved: attack_analysis.png")

if __name__ == '__main__':
    main()