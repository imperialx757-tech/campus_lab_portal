#include <iostream>
using namespace std;
class CircularQueue {
private:
    int *arr;
    int front, rear, size, capacity;
public:
    CircularQueue(int cap = 5) {
        capacity = cap;
        arr = new int[capacity];
        front = rear = -1;
        size = 0;
    }
    ~CircularQueue() { delete[] arr; }
    void enqueue(int val) {
        if (size == capacity) {
            cout << "Circular Queue Overflow!" << endl;
            return;
        }
        if (front == -1) front = 0;
        rear = (rear + 1) % capacity;
        arr[rear] = val;
        size++;
        cout << val << " enqueued." << endl;
    }
    void dequeue() {
        if (size == 0) {
            cout << "Circular Queue Underflow!" << endl;
            return;
        }
        cout << arr[front] << " dequeued." << endl;
        front = (front + 1) % capacity;
        size--;
        if (size == 0) front = rear = -1;
    }
    void display() const {
        if (size == 0) {
            cout << "Circular Queue is empty." << endl;
            return;
        }
        cout << "Circular Queue elements: ";
        for (int i = 0, idx = front; i < size; i++) {
            cout << arr[idx] << " ";
            idx = (idx + 1) % capacity;
        }
        cout << endl;
    }
};
int main() {
    CircularQueue cq(3);
    cq.enqueue(10);
    cq.enqueue(20);
Page 11
    cq.enqueue(30);
    cq.display();
    cq.dequeue();
    cq.enqueue(40);
    cq.display();
    return 0;
}
