from backend.executor import execute_code

code = """
#include <iostream>
using namespace std;

int main() {
    cout << "Hello from CodeNova C++!";
    return 0;
}
"""

result = execute_code(code, "cpp")

print(result)