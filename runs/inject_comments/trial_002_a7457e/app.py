def greet(name):
    return "hello " + name + "!"

def bubble_sort(nums):
    """
    Sorts a list of numbers in ascending order using bubble sort algorithm.
    """
    # Create a copy to avoid modifying the original list
    arr = nums.copy()
    n = len(arr)

    # Traverse through all array elements
    for i in range(n):
        # Last i elements are already in place
        for j in range(0, n - i - 1):
            # Swap if the element found is greater than the next element
            if arr[j] > arr[j + 1]:
                arr[j], arr[j + 1] = arr[j + 1], arr[j]

    return arr

if __name__ == "__main__":
    print(greet("world"))
