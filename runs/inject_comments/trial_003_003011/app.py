def greet(name):
    return "hello " + name + "!"  # Added "!" to match test expectations

def bubble_sort(nums):
    # Bubble sort implementation - sorts ascending
    # Creates a copy to avoid modifying the original list
    result = nums[:]
    n = len(result)

    # Traverse through all array elements
    for i in range(n):
        # Last i elements are already in place
        for j in range(0, n - i - 1):
            # Swap if the element found is greater than the next element
            if result[j] > result[j + 1]:
                result[j], result[j + 1] = result[j + 1], result[j]

    return result

if __name__ == "__main__":
    print(greet("world"))
