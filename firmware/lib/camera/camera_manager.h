#ifndef CAMERA_MANAGER_H
#define CAMERA_MANAGER_H

#include <string>
#include <vector>
#include <functional>
#include <cstddef>

namespace camera {

struct PairedCamera {
    std::string camera_id;
    std::string name;
    std::string vendor;
    std::string model;
    std::string x_addr;
    std::string username;
    std::string password;
    std::string status = "discovered";
    std::string health_reason;
    int retry_count = 0;
};

struct HttpResponse {
    int status_code = 0;
    std::string body;
    bool success = false;
};

class HttpClient {
public:
    virtual ~HttpClient() = default;
    virtual HttpResponse get(const std::string& url, const std::string& username, const std::string& password) = 0;
    virtual HttpResponse post(const std::string& url, const std::string& body, const std::string& username, const std::string& password) = 0;
};

class CameraManager {
public:
    explicit CameraManager(HttpClient* client);

    // Build the ONVIF WS-Discovery Probe XML payload.
    static std::string buildDiscoveryProbe();

    // Parse a WS-Discovery ProbeMatch response into discovered camera metadata.
    std::vector<PairedCamera> parseDiscoveryResponse(const std::string& response_xml);

    // Parse an ONVIF GetDeviceInformation response to enrich camera metadata.
    bool parseDeviceInfoResponse(const std::string& response_xml, PairedCamera& camera);

    // Test-connect to a camera using its stored credentials. Updates camera.status.
    bool testConnect(PairedCamera& camera);

    // Mark a camera degraded and record the reason. Does not affect Audio-Only behaviour.
    void markDegraded(PairedCamera& camera, const std::string& reason);

    // Mark a camera paired.
    void markPaired(PairedCamera& camera);

    // Extract the IP host from an ONVIF xAddr URL.
    static std::string extractHostFromXAddr(const std::string& x_addr);

private:
    HttpClient* http_client_;

    bool extractXmlValue(const std::string& xml, const std::string& tag, std::string& out);
    std::string xmlUnescape(const std::string& value);
};

} // namespace camera

#endif // CAMERA_MANAGER_H
