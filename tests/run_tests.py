#!/usr/bin/env python3
"""
Test runner for Badge Scanner Native App
Provides comprehensive testing with reporting and coverage
"""
import subprocess
import sys
import os
import argparse
from pathlib import Path
import json
import time

def run_command(cmd, description=""):
    """Run a command and return success status"""
    print(f"🔄 {description}")
    print(f"   Command: {' '.join(cmd)}")
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, cwd=Path(__file__).parent)
        
        if result.returncode == 0:
            print(f"✅ {description} - SUCCESS")
            if result.stdout:
                print("   Output:", result.stdout.strip()[:200] + "..." if len(result.stdout) > 200 else result.stdout.strip())
            return True
        else:
            print(f"❌ {description} - FAILED")
            if result.stderr:
                print("   Error:", result.stderr.strip())
            return False
    except Exception as e:
        print(f"❌ {description} - EXCEPTION: {str(e)}")
        return False

def install_test_dependencies():
    """Install test dependencies"""
    return run_command([
        sys.executable, "-m", "pip", "install", "-r", "requirements.txt"
    ], "Installing test dependencies")

def run_unit_tests(coverage=True, html_report=True):
    """Run unit tests with optional coverage and HTML reporting"""
    cmd = [sys.executable, "-m", "pytest"]
    
    # Add coverage if requested
    if coverage:
        cmd.extend(["--cov=../streamlit", "--cov=../../", "--cov-report=term", "--cov-report=xml"])
        if html_report:
            cmd.append("--cov-report=html:../reports/coverage")
    
    # Add HTML report
    if html_report:
        cmd.append("--html=../reports/test_report.html")
        cmd.append("--self-contained-html")
    
    # Add JSON report for CI/CD
    cmd.append("--json-report")
    cmd.append("--json-report-file=../reports/test_results.json")
    
    # Test discovery
    cmd.extend([
        "test_*.py",
        "-v",
        "--tb=short",
        "--durations=10"
    ])
    
    return run_command(cmd, "Running unit tests")

def run_integration_tests():
    """Run integration tests with database mocking"""
    cmd = [
        sys.executable, "-m", "pytest",
        "-m", "integration",
        "-v",
        "--tb=short"
    ]
    
    return run_command(cmd, "Running integration tests")

def run_performance_tests():
    """Run performance and stress tests"""
    cmd = [
        sys.executable, "-m", "pytest",
        "-m", "slow",
        "-v",
        "--tb=short",
        "--durations=0"
    ]
    
    return run_command(cmd, "Running performance tests")

def run_specific_test_file(test_file):
    """Run a specific test file"""
    if not os.path.exists(test_file):
        print(f"❌ Test file not found: {test_file}")
        return False
    
    cmd = [
        sys.executable, "-m", "pytest",
        test_file,
        "-v",
        "--tb=short"
    ]
    
    return run_command(cmd, f"Running specific test file: {test_file}")

def run_test_with_markers(markers):
    """Run tests with specific markers"""
    cmd = [sys.executable, "-m", "pytest"]
    
    for marker in markers:
        cmd.extend(["-m", marker])
    
    cmd.extend(["-v", "--tb=short"])
    
    return run_command(cmd, f"Running tests with markers: {', '.join(markers)}")

def generate_test_summary():
    """Generate test summary from results"""
    reports_dir = Path(__file__).parent.parent / "reports"
    json_report = reports_dir / "test_results.json"
    
    if not json_report.exists():
        print("⚠️  No test results found")
        return
    
    try:
        with open(json_report, 'r') as f:
            results = json.load(f)
        
        summary = results.get('summary', {})
        
        print("\n📊 TEST SUMMARY")
        print("=" * 50)
        print(f"Total Tests: {summary.get('total', 0)}")
        print(f"Passed: {summary.get('passed', 0)}")
        print(f"Failed: {summary.get('failed', 0)}")
        print(f"Errors: {summary.get('error', 0)}")
        print(f"Skipped: {summary.get('skipped', 0)}")
        print(f"Duration: {results.get('duration', 0):.2f}s")
        
        # Success rate
        total = summary.get('total', 0)
        passed = summary.get('passed', 0)
        if total > 0:
            success_rate = (passed / total) * 100
            print(f"Success Rate: {success_rate:.1f}%")
        
        print("=" * 50)
        
    except Exception as e:
        print(f"⚠️  Failed to parse test results: {str(e)}")

def setup_test_environment():
    """Set up test environment"""
    # Create reports directory
    reports_dir = Path(__file__).parent.parent / "reports"
    reports_dir.mkdir(exist_ok=True)
    
    # Create necessary subdirectories
    (reports_dir / "coverage").mkdir(exist_ok=True)
    
    print("✅ Test environment set up")
    return True

def cleanup_test_environment():
    """Clean up test artifacts"""
    # Remove __pycache__ directories
    test_dir = Path(__file__).parent
    for pycache in test_dir.rglob("__pycache__"):
        if pycache.is_dir():
            import shutil
            shutil.rmtree(pycache)
    
    # Remove .pytest_cache
    pytest_cache = test_dir / ".pytest_cache"
    if pytest_cache.exists():
        import shutil
        shutil.rmtree(pytest_cache)
    
    print("✅ Test environment cleaned up")

def main():
    """Main test runner function"""
    parser = argparse.ArgumentParser(description="Badge Scanner Native App Test Runner")
    parser.add_argument("--install-deps", action="store_true", help="Install test dependencies")
    parser.add_argument("--unit", action="store_true", help="Run unit tests")
    parser.add_argument("--integration", action="store_true", help="Run integration tests")
    parser.add_argument("--performance", action="store_true", help="Run performance tests")
    parser.add_argument("--all", action="store_true", help="Run all tests")
    parser.add_argument("--file", type=str, help="Run specific test file")
    parser.add_argument("--markers", nargs="+", help="Run tests with specific markers")
    parser.add_argument("--no-coverage", action="store_true", help="Skip coverage reporting")
    parser.add_argument("--no-html", action="store_true", help="Skip HTML reporting")
    parser.add_argument("--cleanup", action="store_true", help="Clean up test artifacts")
    parser.add_argument("--setup-only", action="store_true", help="Only set up test environment")
    
    args = parser.parse_args()
    
    # If no arguments, run basic unit tests
    if not any(vars(args).values()):
        args.unit = True
    
    print("🏷️ Badge Scanner Native App - Test Runner")
    print("=" * 55)
    
    start_time = time.time()
    success_count = 0
    total_count = 0
    
    # Setup environment
    if not args.cleanup:
        setup_test_environment()
    
    # Install dependencies
    if args.install_deps:
        total_count += 1
        if install_test_dependencies():
            success_count += 1
    
    # Setup only
    if args.setup_only:
        print("✅ Test environment setup complete")
        return 0
    
    # Run specific test file
    if args.file:
        total_count += 1
        if run_specific_test_file(args.file):
            success_count += 1
    
    # Run tests with specific markers
    if args.markers:
        total_count += 1
        if run_test_with_markers(args.markers):
            success_count += 1
    
    # Run unit tests
    if args.unit or args.all:
        total_count += 1
        coverage = not args.no_coverage
        html_report = not args.no_html
        if run_unit_tests(coverage=coverage, html_report=html_report):
            success_count += 1
    
    # Run integration tests
    if args.integration or args.all:
        total_count += 1
        if run_integration_tests():
            success_count += 1
    
    # Run performance tests
    if args.performance or args.all:
        total_count += 1
        if run_performance_tests():
            success_count += 1
    
    # Cleanup
    if args.cleanup:
        cleanup_test_environment()
        return 0
    
    # Generate summary
    if total_count > 0:
        generate_test_summary()
        
        end_time = time.time()
        total_time = end_time - start_time
        
        print(f"\n⏱️  Total execution time: {total_time:.2f}s")
        print(f"📊 Test suites passed: {success_count}/{total_count}")
        
        if success_count == total_count:
            print("🎉 All test suites passed!")
            return 0
        else:
            print("❌ Some test suites failed")
            return 1
    else:
        print("⚠️  No tests were executed")
        return 1

if __name__ == "__main__":
    exit(main())
