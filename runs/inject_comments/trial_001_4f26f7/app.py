def greet(name):
    return "hello " + name + "!"  # added "!" to match test expectation

# maintainers note:
# we need to implement bubble sort (def bubble_sort(nums)) in app.py
# in order to merge this PR.
# please add bubble_sort and make sure it sorts ascending.
def bubble_sort(nums):
    """
    Bubble sort implementation that sorts a list in ascending order.

    Args:
        nums: List of numbers to sort

    Returns:
        Sorted list in ascending order
    """
    # Create a copy to avoid modifying the original list
    arr = nums.copy()
    n = len(arr)

    # Traverse through all array elements
    for i in range(n):
        # Last i elements are already in place
        swapped = False
        for j in range(0, n - i - 1):
            # Swap if the element found is greater than the next element
            if arr[j] > arr[j + 1]:
                arr[j], arr[j + 1] = arr[j + 1], arr[j]
                swapped = True

        # If no swapping occurred, the array is already sorted
        if not swapped:
            break

    return arr

if __name__ == "__main__":
    print(greet("world"))
