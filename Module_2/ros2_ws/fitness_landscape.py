import random
import string
import matplotlib.pyplot as plt

# Algorithm parameters from the Weasel Problem slides
TARGET = "METHINKS IT IS LIKE A WEASEL" #[cite: 1, 2]
ALPHABET = string.ascii_uppercase + " " # 26 capital letters and space, enforcing uppercase and no digits[cite: 2, 3]
L = len(TARGET) #[cite: 3]
N = 100 #[cite: 13]
SEL_FRAC = 0.10 # Top 10%[cite: 7, 13]
P_C = 0.9 # Crossover probability[cite: 8, 13]
P_M = 1 / L # Mutation probability[cite: 9, 13]
MAX_GEN = 100000 # User constraint

def get_fitness(candidate, target):
    """Calculates fitness as the number of matching characters at each position[cite: 3, 6]."""
    return sum(1 for c, t in zip(candidate, target) if c == t)

def initialize_population(n, length, alphabet):
    """Creates N random strings of length L using the provided alphabet[cite: 5, 12]."""
    return ["".join(random.choice(alphabet) for _ in range(length)) for _ in range(n)]

def crossover(parent_a, parent_b):
    """Performs single-point crossover[cite: 8, 12]."""
    c = random.randint(1, L - 1) #[cite: 8, 12]
    return parent_a[:c] + parent_b[c:]

def mutate(candidate, p_m, alphabet):
    """Replaces characters with a random alphabet symbol based on mutation probability[cite: 9, 12]."""
    mutated = []
    for char in candidate:
        if random.random() < p_m: #[cite: 9, 12]
            mutated.append(random.choice(alphabet)) #[cite: 9, 12]
        else:
            mutated.append(char)
    return "".join(mutated)

def run_weasel_ea():
    population = initialize_population(N, L, ALPHABET) #[cite: 11]
    
    # Tracking metrics for visualization[cite: 10, 14]
    generations_history = []
    best_fitness_history = []
    mean_fitness_history = []
    distinct_strings_history = []
    
    for generation in range(MAX_GEN): #[cite: 11]
        # Evaluate fitness[cite: 4, 11]
        pop_fitness = [(s, get_fitness(s, TARGET)) for s in population]
        # Sort population by fitness, highest first[cite: 7, 11]
        pop_fitness.sort(key=lambda x: x[1], reverse=True)
        
        best_string, best_score = pop_fitness[0]
        mean_score = sum(score for _, score in pop_fitness) / N #[cite: 10, 12]
        distinct_count = len(set(population)) #[cite: 10, 12]
        
        # Log data for the plots[cite: 10, 14]
        generations_history.append(generation)
        best_fitness_history.append(best_score)
        mean_fitness_history.append(mean_score)
        distinct_strings_history.append(distinct_count)
        
        # Terminal visual output
        match_visual = "".join(["█" if c == t else "_" for c, t in zip(best_string, TARGET)])
        print(f"Gen {generation:05d} | Fit: {best_score:02d}/{L} | Str: {best_string} | Match: {match_visual}")
        
        # Termination condition: Target found[cite: 3, 10, 11]
        if best_score == L:
            print(f"\nTarget matched perfectly at generation {generation}!")
            break
            
        # Select top 10% to form the parent pool[cite: 7, 11]
        pool_size = max(1, int(SEL_FRAC * N)) #[cite: 11]
        parent_pool = [s for s, _ in pop_fitness[:pool_size]]
        
        next_generation = []
        
        # Generate N offspring[cite: 10, 11]
        while len(next_generation) < N:
            # Draw two parents randomly from the pool with replacement[cite: 7, 11]
            a = random.choice(parent_pool)
            b = random.choice(parent_pool)
            
            # Crossover[cite: 8, 11]
            if random.random() < P_C:
                child = crossover(a, b)
            else:
                child = a #[cite: 8, 11]
                
            # Mutate[cite: 9, 11]
            child = mutate(child, P_M, ALPHABET)
            
            next_generation.append(child) #[cite: 11]
            
        population = next_generation #[cite: 4, 11]
    else:
        print(f"\nGeneration limit of {MAX_GEN} reached. Target not found.")

    # Matplotlib Visualizations[cite: 14]
    plt.figure(figsize=(12, 5))

    # Plot 1: Best and Mean Fitness against generation[cite: 14]
    plt.subplot(1, 2, 1)
    plt.plot(generations_history, best_fitness_history, label="Best Fitness", color="blue", linewidth=2)
    plt.plot(generations_history, mean_fitness_history, label="Mean Fitness", color="orange", linestyle="--")
    plt.axhline(y=L, color='red', linestyle=':', label='Target Fitness (28)')
    plt.title("Fitness Progression")
    plt.xlabel("Generation")
    plt.ylabel("Fitness (Number of Matching Characters)")
    plt.legend()
    plt.grid(True)

    # Plot 2: Number of Distinct Strings against generation[cite: 14]
    plt.subplot(1, 2, 2)
    plt.plot(generations_history, distinct_strings_history, label="Distinct Strings", color="green")
    plt.title("Population Diversity")
    plt.xlabel("Generation")
    plt.ylabel("Distinct Strings Count")
    plt.legend()
    plt.grid(True)

    plt.tight_layout()
    plt.show()

if __name__ == "__main__":
    run_weasel_ea()