#include "speaker_manager.h"
#include <sstream>

namespace speaker {

SpeakerManager::SpeakerManager(camera::HttpClient* client) : http_client_(client) {}

bool SpeakerManager::testConnect(PairedSpeaker& speaker) {
    if (!http_client_) {
        markDegraded(speaker, "no http client");
        return false;
    }

    if (speaker.host.empty()) {
        markDegraded(speaker, "invalid host");
        return false;
    }

    // Hikvision IP speaker status/health check endpoint (ISAPI)
    std::string url = "http://" + speaker.host + "/ISAPI/System/status";
    camera::HttpResponse response = http_client_->get(url, speaker.username, speaker.password);

    if (response.success && response.status_code == 200) {
        markPaired(speaker);
        return true;
    }

    markDegraded(speaker, "test-connect failed: HTTP " + std::to_string(response.status_code));
    return false;
}

bool SpeakerManager::play(PairedSpeaker& speaker, const PlayRequest& request) {
    if (!http_client_) {
        markDegraded(speaker, "no http client");
        return false;
    }

    if (speaker.host.empty()) {
        markDegraded(speaker, "invalid host");
        return false;
    }

    // ISAPI audio output command for Hikvision IP speakers.
    // The exact endpoint and JSON body follow the Hikvision IP Speaker ISAPI interface.
    std::string url = "http://" + speaker.host + "/ISAPI/System/Audio/AudioOut";

    std::ostringstream body;
    body << "{\n"
         << "  \"audioVolume\": " << request.volume << ",\n"
         << "  \"loopPlaybackTimes\": " << request.loop_times << ",\n"
         << "  \"audioId\": \"" << request.audio_id << "\"\n"
         << "}";

    camera::HttpResponse response = http_client_->post(url, body.str(), speaker.username, speaker.password);

    if (response.success && response.status_code == 200) {
        return true;
    }

    markDegraded(speaker, "play failed: HTTP " + std::to_string(response.status_code));
    return false;
}

void SpeakerManager::markDegraded(PairedSpeaker& speaker, const std::string& reason) {
    speaker.status = "degraded";
    speaker.health_reason = reason;
    speaker.retry_count++;
}

void SpeakerManager::markPaired(PairedSpeaker& speaker) {
    speaker.status = "paired";
    speaker.health_reason.clear();
    speaker.retry_count = 0;
}

} // namespace speaker
