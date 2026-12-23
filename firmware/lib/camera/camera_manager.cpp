#include "camera_manager.h"
#include <sstream>
#include <cstdio>
#include <cstring>

namespace camera {

CameraManager::CameraManager(HttpClient* client) : http_client_(client) {}

std::string CameraManager::buildDiscoveryProbe() {
    return R"(<?xml version="1.0" encoding="UTF-8"?>
<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope" xmlns:a="http://schemas.xmlsoap.org/ws/2004/08/addressing">
  <s:Header>
    <a:Action mustUnderstand="1">http://schemas.xmlsoap.org/ws/2005/04/discovery/Probe</a:Action>
    <a:MessageID>urn:uuid:probe-001</a:MessageID>
    <a:To mustUnderstand="1">urn:schemas-xmlsoap-org:ws:2005:04:discovery</a:To>
  </s:Header>
  <s:Body>
    <Probe xmlns="http://schemas.xmlsoap.org/ws/2005/04/discovery">
      <Types>dn:NetworkVideoTransmitter</Types>
    </Probe>
  </s:Body>
</s:Envelope>)";
}

std::vector<PairedCamera> CameraManager::parseDiscoveryResponse(const std::string& response_xml) {
    std::vector<PairedCamera> cameras;
    std::size_t pos = 0;

    while ((pos = response_xml.find("<ProbeMatch>", pos)) != std::string::npos) {
        std::size_t end = response_xml.find("</ProbeMatch>", pos);
        if (end == std::string::npos) break;

        std::string match = response_xml.substr(pos, end - pos + std::strlen("</ProbeMatch>"));
        PairedCamera cam;

        if (extractXmlValue(match, "Address", cam.camera_id)) {
            // ONVIF Address is usually urn:uuid:<id>. Use the last colon or slash
            // segment as a stable local id.
            std::size_t last_sep = cam.camera_id.find_last_of('/');
            if (last_sep == std::string::npos) {
                last_sep = cam.camera_id.find_last_of(':');
            }
            if (last_sep != std::string::npos) {
                cam.camera_id = cam.camera_id.substr(last_sep + 1);
            }
        }

        extractXmlValue(match, "XAddrs", cam.x_addr);
        cam.name = "Discovered Camera";
        cam.vendor = "unknown";
        cam.status = "discovered";

        if (!cam.x_addr.empty()) {
            cameras.push_back(cam);
        }
        pos = end + strlen("</ProbeMatch>");
    }

    return cameras;
}

bool CameraManager::parseDeviceInfoResponse(const std::string& response_xml, PairedCamera& camera) {
    std::string manufacturer;
    std::string model;
    bool found = false;

    if (extractXmlValue(response_xml, "Manufacturer", manufacturer)) {
        camera.vendor = xmlUnescape(manufacturer);
        found = true;
    }
    if (extractXmlValue(response_xml, "Model", model)) {
        camera.model = xmlUnescape(model);
        found = true;
    }

    return found;
}

bool CameraManager::testConnect(PairedCamera& camera) {
    if (!http_client_) {
        markDegraded(camera, "no http client");
        return false;
    }

    std::string host = extractHostFromXAddr(camera.x_addr);
    if (host.empty()) {
        markDegraded(camera, "invalid x_addr");
        return false;
    }

    // Hikvision ISAPI System/capabilities endpoint is a lightweight test-connect target.
    std::string url = "http://" + host + "/ISAPI/System/capabilities";
    HttpResponse response = http_client_->get(url, camera.username, camera.password);

    if (response.success && response.status_code == 200) {
        markPaired(camera);
        return true;
    }

    markDegraded(camera, "test-connect failed: HTTP " + std::to_string(response.status_code));
    return false;
}

void CameraManager::markDegraded(PairedCamera& camera, const std::string& reason) {
    camera.status = "degraded";
    camera.health_reason = reason;
    camera.retry_count++;
}

void CameraManager::markPaired(PairedCamera& camera) {
    camera.status = "paired";
    camera.health_reason.clear();
    camera.retry_count = 0;
}

std::string CameraManager::extractHostFromXAddr(const std::string& x_addr) {
    if (x_addr.empty()) return "";

    std::size_t proto_end = x_addr.find("://");
    std::size_t start = (proto_end == std::string::npos) ? 0 : proto_end + 3;
    std::size_t slash = x_addr.find('/', start);
    std::size_t colon = x_addr.find(':', start);

    std::size_t end = std::min(slash, colon == std::string::npos ? slash : colon);
    if (end == std::string::npos) {
        return x_addr.substr(start);
    }
    return x_addr.substr(start, end - start);
}

bool CameraManager::extractXmlValue(const std::string& xml, const std::string& tag, std::string& out) {
    std::string open_tag = "<" + tag + ">";
    std::string close_tag = "</" + tag + ">";

    std::size_t start = xml.find(open_tag);
    if (start == std::string::npos) {
        // Try namespaced variant (e.g., <tds:Manufacturer>)
        std::string ns_open = "<";
        std::size_t ns_pos = xml.find(ns_open);
        while (ns_pos != std::string::npos) {
            std::size_t tag_end = xml.find(">", ns_pos);
            if (tag_end == std::string::npos) break;
            std::string full_tag = xml.substr(ns_pos + 1, tag_end - ns_pos - 1);
            std::size_t colon = full_tag.find(':');
            if (colon != std::string::npos) {
                std::string local = full_tag.substr(colon + 1);
                if (local == tag) {
                    start = ns_pos;
                    open_tag = "<" + full_tag + ">";
                    break;
                }
            }
            ns_pos = xml.find("<", tag_end + 1);
        }
    }

    if (start == std::string::npos) return false;

    std::size_t value_start = start + open_tag.length();
    std::size_t value_end = xml.find(close_tag, value_start);
    if (value_end == std::string::npos) return false;

    out = xml.substr(value_start, value_end - value_start);
    return true;
}

std::string CameraManager::xmlUnescape(const std::string& value) {
    std::string result = value;
    // Minimal XML unescape for the values we care about.
    std::size_t pos = 0;
    while ((pos = result.find("&amp;", pos)) != std::string::npos) {
        result.replace(pos, 5, "&");
        pos += 1;
    }
    pos = 0;
    while ((pos = result.find("&lt;", pos)) != std::string::npos) {
        result.replace(pos, 4, "<");
        pos += 1;
    }
    pos = 0;
    while ((pos = result.find("&gt;", pos)) != std::string::npos) {
        result.replace(pos, 4, ">");
        pos += 1;
    }
    return result;
}

} // namespace camera
