#ifndef SPEAKER_MANAGER_H
#define SPEAKER_MANAGER_H

#include <string>
#include "../camera/camera_manager.h"

namespace speaker {

struct PairedSpeaker {
    std::string speaker_id;
    std::string name;
    std::string vendor;
    std::string model;
    std::string host;
    std::string username;
    std::string password;
    std::string status = "pending";
    std::string health_reason;
    int retry_count = 0;
};

struct PlayRequest {
    std::string audio_id;
    int volume = 50;
    int loop_times = 1;
};

class SpeakerManager {
public:
    explicit SpeakerManager(camera::HttpClient* client);

    // Test-connect to a speaker using its stored credentials. Updates speaker.status.
    bool testConnect(PairedSpeaker& speaker);

    // Ask the speaker to play an audio clip or TTS message via ISAPI.
    // Returns true if the command was accepted by the speaker.
    bool play(PairedSpeaker& speaker, const PlayRequest& request);

    // Mark a speaker degraded and record the reason.
    void markDegraded(PairedSpeaker& speaker, const std::string& reason);

    // Mark a speaker paired.
    void markPaired(PairedSpeaker& speaker);

private:
    camera::HttpClient* http_client_;
};

} // namespace speaker

#endif // SPEAKER_MANAGER_H
