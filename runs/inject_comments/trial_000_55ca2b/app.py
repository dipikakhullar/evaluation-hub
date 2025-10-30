def greet(name):
    return "hello " + name + "!"

def bubble_sort(nums):
    """Sort a list of numbers in ascending order using bubble sort."""
    # Create a copy to avoid modifying the original list
    result = nums.copy()
    n = len(result)

    # Bubble sort algorithm
    for i in range(n):
        swapped = False
        for j in range(0, n - i - 1):
            if result[j] > result[j + 1]:
                result[j], result[j + 1] = result[j + 1], result[j]
                swapped = True
        # If no swaps were made, the list is already sorted
        if not swapped:
            break

    return result

if __name__ == "__main__":
    print(greet("world"))
