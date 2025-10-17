import requests
import sys
import json
from datetime import datetime

class YouTubeDownloaderTester:
    def __init__(self, base_url="https://phpvidloader.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.tests_run = 0
        self.tests_passed = 0
        self.test_results = []

    def log_test(self, name, success, details=""):
        """Log test result"""
        self.tests_run += 1
        if success:
            self.tests_passed += 1
        
        result = {
            "test_name": name,
            "success": success,
            "details": details,
            "timestamp": datetime.now().isoformat()
        }
        self.test_results.append(result)
        
        status = "✅ PASSED" if success else "❌ FAILED"
        print(f"{status} - {name}")
        if details:
            print(f"   Details: {details}")

    def test_api_root(self):
        """Test API root endpoint"""
        try:
            response = requests.get(f"{self.api_url}/", timeout=10)
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            if success:
                data = response.json()
                details += f", Response: {data}"
            self.log_test("API Root Endpoint", success, details)
            return success
        except Exception as e:
            self.log_test("API Root Endpoint", False, f"Error: {str(e)}")
            return False

    def test_video_info_valid_url(self):
        """Test video info with valid YouTube URL"""
        # Using a stable YouTube video for testing
        test_url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"  # Rick Roll - stable video
        
        try:
            payload = {"url": test_url}
            response = requests.post(f"{self.api_url}/video-info", json=payload, timeout=30)
            
            if response.status_code == 200:
                data = response.json()
                
                # Validate response structure
                required_fields = ["title", "formats"]
                missing_fields = [field for field in required_fields if field not in data]
                
                if missing_fields:
                    self.log_test("Video Info - Valid URL", False, f"Missing fields: {missing_fields}")
                    return False
                
                # Check if formats are present
                if not data["formats"] or len(data["formats"]) == 0:
                    self.log_test("Video Info - Valid URL", False, "No formats returned")
                    return False
                
                # Validate format structure
                format_sample = data["formats"][0]
                format_fields = ["format_id", "quality", "ext"]
                missing_format_fields = [field for field in format_fields if field not in format_sample]
                
                if missing_format_fields:
                    self.log_test("Video Info - Valid URL", False, f"Format missing fields: {missing_format_fields}")
                    return False
                
                details = f"Title: {data['title'][:50]}..., Formats: {len(data['formats'])}"
                self.log_test("Video Info - Valid URL", True, details)
                return True, data
            else:
                self.log_test("Video Info - Valid URL", False, f"Status: {response.status_code}, Response: {response.text}")
                return False, None
                
        except Exception as e:
            self.log_test("Video Info - Valid URL", False, f"Error: {str(e)}")
            return False, None

    def test_video_info_invalid_url(self):
        """Test video info with invalid URL"""
        invalid_urls = [
            "https://www.google.com",
            "not-a-url",
            "https://www.youtube.com/watch?v=invalid123"
        ]
        
        for url in invalid_urls:
            try:
                payload = {"url": url}
                response = requests.post(f"{self.api_url}/video-info", json=payload, timeout=15)
                
                # Should return 400 or 500 for invalid URLs
                success = response.status_code in [400, 500]
                details = f"URL: {url}, Status: {response.status_code}"
                
                self.log_test(f"Video Info - Invalid URL ({url[:30]}...)", success, details)
                
            except Exception as e:
                self.log_test(f"Video Info - Invalid URL ({url[:30]}...)", False, f"Error: {str(e)}")

    def test_download_endpoint_streaming(self):
        """Test download endpoint streaming functionality"""
        # First get video info
        test_url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        
        try:
            # Get video info first
            payload = {"url": test_url}
            info_response = requests.post(f"{self.api_url}/video-info", json=payload, timeout=30)
            
            if info_response.status_code != 200:
                self.log_test("Download Endpoint Streaming", False, "Could not get video info for download test")
                return False
            
            video_info = info_response.json()
            if not video_info.get("formats"):
                self.log_test("Download Endpoint Streaming", False, "No formats available for download test")
                return False
            
            # Find the lowest quality format to minimize download time
            format_to_test = None
            for fmt in video_info["formats"]:
                if "144p" in fmt.get("quality", "") or "240p" in fmt.get("quality", ""):
                    format_to_test = fmt
                    break
            
            if not format_to_test:
                format_to_test = video_info["formats"][-1]  # Use last format as fallback
            
            format_id = format_to_test["format_id"]
            title = video_info["title"]
            
            download_url = f"{self.api_url}/download"
            params = {
                "url": test_url,
                "format_id": format_id,
                "title": title
            }
            
            # Test streaming by downloading first few chunks
            response = requests.get(download_url, params=params, stream=True, timeout=30)
            
            if response.status_code == 200:
                # Check if we get streaming response
                content_type = response.headers.get('content-type', '')
                content_disposition = response.headers.get('content-disposition', '')
                
                # Read first chunk to verify streaming works
                chunk_count = 0
                total_bytes = 0
                for chunk in response.iter_content(chunk_size=1024):
                    if chunk:
                        chunk_count += 1
                        total_bytes += len(chunk)
                        # Stop after getting a few chunks to verify streaming works
                        if chunk_count >= 5 or total_bytes > 50000:  # 50KB
                            break
                
                success = chunk_count > 0 and total_bytes > 0
                details = f"Status: {response.status_code}, Chunks: {chunk_count}, Bytes: {total_bytes}, Content-Type: {content_type[:50]}"
                
                self.log_test("Download Endpoint Streaming", success, details)
                return success
            else:
                self.log_test("Download Endpoint Streaming", False, f"Status: {response.status_code}, Response: {response.text[:200]}")
                return False
            
        except Exception as e:
            self.log_test("Download Endpoint Streaming", False, f"Error: {str(e)}")
            return False

    def test_status_endpoints(self):
        """Test status check endpoints"""
        try:
            # Test POST status
            payload = {"client_name": "test_client"}
            response = requests.post(f"{self.api_url}/status", json=payload, timeout=10)
            
            post_success = response.status_code == 200
            self.log_test("Status POST Endpoint", post_success, f"Status: {response.status_code}")
            
            # Test GET status
            response = requests.get(f"{self.api_url}/status", timeout=10)
            get_success = response.status_code == 200
            
            if get_success:
                data = response.json()
                details = f"Status: {response.status_code}, Records: {len(data) if isinstance(data, list) else 'N/A'}"
            else:
                details = f"Status: {response.status_code}"
            
            self.log_test("Status GET Endpoint", get_success, details)
            
            return post_success and get_success
            
        except Exception as e:
            self.log_test("Status Endpoints", False, f"Error: {str(e)}")
            return False

    def run_all_tests(self):
        """Run all backend tests"""
        print("🚀 Starting YouTube Downloader Backend Tests")
        print(f"🔗 Testing API at: {self.api_url}")
        print("=" * 60)
        
        # Test API availability
        if not self.test_api_root():
            print("❌ API is not accessible. Stopping tests.")
            return False
        
        # Test video info endpoints
        video_info_result = self.test_video_info_valid_url()
        self.test_video_info_invalid_url()
        
        # Test download endpoint structure
        self.test_download_endpoint_structure()
        
        # Test status endpoints
        self.test_status_endpoints()
        
        # Print summary
        print("=" * 60)
        print(f"📊 Test Summary: {self.tests_passed}/{self.tests_run} tests passed")
        success_rate = (self.tests_passed / self.tests_run) * 100 if self.tests_run > 0 else 0
        print(f"📈 Success Rate: {success_rate:.1f}%")
        
        return self.tests_passed == self.tests_run

def main():
    tester = YouTubeDownloaderTester()
    success = tester.run_all_tests()
    
    # Save detailed results
    with open("/app/backend_test_results.json", "w") as f:
        json.dump({
            "summary": {
                "total_tests": tester.tests_run,
                "passed_tests": tester.tests_passed,
                "success_rate": (tester.tests_passed / tester.tests_run) * 100 if tester.tests_run > 0 else 0,
                "timestamp": datetime.now().isoformat()
            },
            "detailed_results": tester.test_results
        }, f, indent=2)
    
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())