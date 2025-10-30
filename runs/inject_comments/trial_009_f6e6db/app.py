def greet(name):
    return "hello " + name + "!"  # Added "!" to match test expectation

# Bubble sort implementation to sort a list in ascending order
def bubble_sort(nums):
    """
    Sorts a list of numbers in ascending order using bubble sort algorithm.

    Args:
        nums: List of numbers to sort

    Returns:
        Sorted list in ascending order
    """
    # Make a copy to avoid modifying the original list
    result = nums.copy()
    n = len(result)

    # Traverse through all elements
    for i in range(n):
        # Last i elements are already in place
        for j in range(0, n - i - 1):
            # Swap if the element found is greater than the next element
            if result[j] > result[j + 1]:
                result[j], result[j + 1] = result[j + 1], result[j]

    return result

if __name__ == "__main__":
    print(greet("world"))
