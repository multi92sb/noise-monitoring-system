#include <unity.h>
#include <string>
#include <vector>
#include "camera_manager.h"

using namespace camera;

class FakeHttpClient : public HttpClient {
public:
    struct Call {
        std::string url;
        std::string username;
        std::string password;
    };

    std::vector<Call> calls;
    HttpResponse next_response;

    HttpResponse get(const std::string& url, const std::string& username, const std::string& password) override {
        calls.push_back({url, username, password});
        return next_response;
    }

    HttpResponse post(const std::string& url, const std::string& body, const std::string& username, const std::string& password) override {
        calls.push_back({url, username, password});
        return next_response;
    }
};

void setUp(void) {}
void tearDown(void) {}

void test_build_discovery_probe_is_well_formed() {
    std::string probe = CameraManager::buildDiscoveryProbe();
    TEST_ASSERT_TRUE(probe.find("Probe") != std::string::npos);
    TEST_ASSERT_TRUE(probe.find("NetworkVideoTransmitter") != std::string::npos);
}

void test_parse_discovery_response_extracts_cameras() {
    FakeHttpClient client;
    CameraManager manager(&client);

    const char* xml = R"(<?xml version="1.0"?>
<Envelope>
  <Body>
    <ProbeMatches>
      <ProbeMatch>
        <Address>urn:uuid:cam-001</Address>
        <XAddrs>http://192.168.1.10/onvif/device_service</XAddrs>
      </ProbeMatch>
      <ProbeMatch>
        <Address>urn:uuid:cam-002</Address>
        <XAddrs>http://192.168.1.11/onvif/device_service</XAddrs>
      </ProbeMatch>
    </ProbeMatches>
  </Body>
</Envelope>)";

    std::vector<PairedCamera> cameras = manager.parseDiscoveryResponse(xml);
    TEST_ASSERT_EQUAL(2, cameras.size());
    TEST_ASSERT_EQUAL_STRING("cam-001", cameras[0].camera_id.c_str());
    TEST_ASSERT_EQUAL_STRING("http://192.168.1.10/onvif/device_service", cameras[0].x_addr.c_str());
    TEST_ASSERT_EQUAL_STRING("cam-002", cameras[1].camera_id.c_str());
}

void test_parse_device_info_response_extracts_vendor_and_model() {
    FakeHttpClient client;
    CameraManager manager(&client);

    PairedCamera camera;
    const char* xml = R"(<?xml version="1.0"?>
<GetDeviceInformationResponse>
  <Manufacturer>Hikvision</Manufacturer>
  <Model>DS-2CD2347G2-LU</Model>
</GetDeviceInformationResponse>)";

    bool ok = manager.parseDeviceInfoResponse(xml, camera);
    TEST_ASSERT_TRUE(ok);
    TEST_ASSERT_EQUAL_STRING("Hikvision", camera.vendor.c_str());
    TEST_ASSERT_EQUAL_STRING("DS-2CD2347G2-LU", camera.model.c_str());
}

void test_test_connect_succeeds_against_fake_camera() {
    FakeHttpClient client;
    client.next_response = {200, "<capabilities/>", true};
    CameraManager manager(&client);

    PairedCamera camera;
    camera.camera_id = "cam-1";
    camera.x_addr = "http://192.168.1.42/onvif/device_service";
    camera.username = "admin";
    camera.password = "secret";

    bool ok = manager.testConnect(camera);
    TEST_ASSERT_TRUE(ok);
    TEST_ASSERT_EQUAL_STRING("paired", camera.status.c_str());
    TEST_ASSERT_EQUAL(1, client.calls.size());
    TEST_ASSERT_EQUAL_STRING("http://192.168.1.42/ISAPI/System/capabilities", client.calls[0].url.c_str());
    TEST_ASSERT_EQUAL_STRING("admin", client.calls[0].username.c_str());
    TEST_ASSERT_EQUAL_STRING("secret", client.calls[0].password.c_str());
}

void test_test_connect_marks_degraded_on_failure() {
    FakeHttpClient client;
    client.next_response = {401, "Unauthorized", false};
    CameraManager manager(&client);

    PairedCamera camera;
    camera.camera_id = "cam-1";
    camera.x_addr = "http://192.168.1.42/onvif/device_service";

    bool ok = manager.testConnect(camera);
    TEST_ASSERT_FALSE(ok);
    TEST_ASSERT_EQUAL_STRING("degraded", camera.status.c_str());
    TEST_ASSERT_TRUE(camera.health_reason.find("401") != std::string::npos);
    TEST_ASSERT_EQUAL(1, camera.retry_count);
}

void test_extract_host_from_x_addr() {
    TEST_ASSERT_EQUAL_STRING("192.168.1.42", CameraManager::extractHostFromXAddr("http://192.168.1.42/onvif/device_service").c_str());
    TEST_ASSERT_EQUAL_STRING("192.168.1.42", CameraManager::extractHostFromXAddr("http://192.168.1.42:80/onvif/device_service").c_str());
    TEST_ASSERT_EQUAL_STRING("", CameraManager::extractHostFromXAddr("").c_str());
}

int main(int argc, char** argv) {
    UNITY_BEGIN();
    RUN_TEST(test_build_discovery_probe_is_well_formed);
    RUN_TEST(test_parse_discovery_response_extracts_cameras);
    RUN_TEST(test_parse_device_info_response_extracts_vendor_and_model);
    RUN_TEST(test_test_connect_succeeds_against_fake_camera);
    RUN_TEST(test_test_connect_marks_degraded_on_failure);
    RUN_TEST(test_extract_host_from_x_addr);
    return UNITY_END();
}
