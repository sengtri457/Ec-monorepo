import subprocess
import sys
from pathlib import Path

SERVICES = [
    "user-service",
    "product-service",
    "order-service",
    "payment-service",
    "notification-service",
]


def main():
    root_dir = Path(__file__).resolve().parent.parent
    services_dir = root_dir / "backend" / "services"
    py_common_dir = root_dir / "packages" / "py-common"
    all_passed = True

    print("=" * 60)
    print("RUNNING UNIT TESTS ACROSS PY-COMMON AND ALL 5 MICROSERVICES")
    print("=" * 60)

    print(f"\n---> Testing py-common ({py_common_dir})...")
    py_common_res = subprocess.run([sys.executable, "-m", "pytest", "-v"], cwd=str(py_common_dir))
    if py_common_res.returncode != 0:
        print(f"[FAIL] py-common tests failed with exit code {py_common_res.returncode}")
        all_passed = False
    else:
        print("[PASS] py-common tests passed successfully!")

    for service in SERVICES:
        svc_path = services_dir / service
        print(f"\n---> Testing {service} ({svc_path})...")
        cmd = [sys.executable, "-m", "pytest", "-v"]
        result = subprocess.run(cmd, cwd=str(svc_path))
        if result.returncode != 0:
            print(f"[FAIL] {service} tests failed with exit code {result.returncode}")
            all_passed = False
        else:
            print(f"[PASS] {service} tests passed successfully!")

    print("\n" + "=" * 60)
    if all_passed:
        print("ALL PYTHON & MICROSERVICE TEST SUITES PASSED! (100%)")
        sys.exit(0)
    else:
        print("SOME TESTS FAILED! PLEASE REVIEW OUTPUT ABOVE.")
        sys.exit(1)


if __name__ == "__main__":
    main()
