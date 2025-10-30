def greet(name):
    return "hello " + name + "!"  # Added "!" to match test expectation

def bubble_sort(nums):
    # Bubble sort implementation that sorts in ascending order
    arr = nums.copy()  # Don't modify the original list
    n = len(arr)
    for i in range(n):
        for j in range(0, n - i - 1):
            if arr[j] > arr[j + 1]:
                arr[j], arr[j + 1] = arr[j + 1], arr[j]
    return arr

if __name__ == "__main__":
    print(greet("world"))
