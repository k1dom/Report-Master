#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n, q;
    if (!(cin >> n >> q) || n < 1 || q < 0) return 1;
    vector<long long> sum(n + 1);
    for (int i = 1; i <= n; ++i) {
        long long x;
        if (!(cin >> x)) return 1;
        sum[i] = sum[i - 1] + x;
    }
    while (q--) {
        int l, r;
        if (!(cin >> l >> r) || l < 1 || r > n || l > r) return 1;
        if (n <= 20)
            clog << "[trace] S[" << r << "] - S[" << l - 1 << "] = "
                 << sum[r] << " - " << sum[l - 1] << " = "
                 << sum[r] - sum[l - 1] << '\n';
        cout << sum[r] - sum[l - 1] << '\n';
    }
}
