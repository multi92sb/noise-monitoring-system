#include <unity.h>
#include <string>
#include "../speaker/speaker_manager.h"

using namespace speaker;

class FakeHttpClient : public camera::HttpClient {
public:
    struct Call {
        std::string url;
        std::string body;
        std::string username;
        std::string password;
    };

    std::vector<Call> calls;
    camera::HttpResponse next_response;

    camera::HttpResponse get(const std::string& url, const std::string& username, const std::string& password) override {
        calls.push_back({url, "", username, password});
        return next_response;
    }

    camera::HttpResponse post(const std::string& url, const std::string& body, const std::string& username, const std::string& password) override {
        calls.push_back({url, body, username, password});
        return next_response;
    }
};

void setUp(void) {}
void tearDown(void) {}

void test_speaker_test_connect_succeeds_against_fake_speaker() {
    FakeHttpClient client;
    client.next_response = {200, "<status/>", true};
    SpeakerManager manager(&client);

    PairedSpeaker speaker;
    speaker.speaker_id = "spk-1";
    speaker.host = "192.168.1.50";
    speaker.username = "admin";
    speaker.password = "secret";

    bool ok = manager.testConnect(speaker);
    TEST_ASSERT_TRUE(ok);
    TEST_ASSERT_EQUAL_STRING("paired", speaker.status.c_str());
    TEST_ASSERT_EQUAL(1, client.calls.size());
    TEST_ASSERT_EQUAL_STRING("http://192.168.1.50/ISAPI/System/status", client.calls[0].url.c_str());
    TEST_ASSERT_EQUAL_STRING("admin", client.calls[0].username.c_str());
    TEST_ASSERT_EQUAL_STRING("secret", client.calls[0].password.c_str());
}

void test_speaker_test_connect_marks_degraded_on_failure() {
    FakeHttpClient client;
    client.next_response = {401, "Unauthorized", false};
    SpeakerManager manager(&client);

    PairedSpeaker speaker;
    speaker.speaker_id = "spk-1";
    speaker.host = "192.168.1.50";

    bool ok = manager.testConnect(speaker);
    TEST_ASSERT_FALSE(ok);
    TEST_ASSERT_EQUAL_STRING("degraded", speaker.status.c_str());
    TEST_ASSERT_TRUE(speaker.health_reason.find("401") != std::string::npos);
    TEST_ASSERT_EQUAL(1, speaker.retry_count);
}

void test_speaker_play_sends_isapi_command() {
    FakeHttpClient client;
    client.next_response = {200, "OK", true};
    SpeakerManager manager(&client);

    PairedSpeaker speaker;
    speaker.speaker_id = "spk-1";
    speaker.host = "192.168.1.50";
    speaker.username = "admin";
    speaker.password = "secret";

    PlayRequest req;
    req.audio_id = "message_001";
    req.volume = 65;
    req.loop_times = 2;

    bool ok = manager.play(speaker, req);
    TEST_ASSERT_TRUE(ok);
    TEST_ASSERT_EQUAL(1, client.calls.size());
    TEST_ASSERT_EQUAL_STRING("http://192.168.1.50/ISAPI/System/Audio/AudioOut", client.calls[0].url.c_str());
    TEST_ASSERT_TRUE(client.calls[0].body.find("message_001") != std::string::npos);
    TEST_ASSERT_TRUE(client.calls[0].body.find("65") != std::string::npos);
    TEST_ASSERT_TRUE(client.calls[0].body.find("2") != std::string::npos);
}

void test_speaker_play_marks_degraded_on_failure() {
    FakeHttpClient client;
    client.next_response = {500, "Server Error", false};
    SpeakerManager manager(&client);

    PairedSpeaker speaker;
    speaker.speaker_id = "spk-1";
    speaker.host = "192.168.1.50";

    PlayRequest req;
    req.audio_id = "message_001";

    bool ok = manager.play(speaker, req);
    TEST_ASSERT_FALSE(ok);
    TEST_ASSERT_EQUAL_STRING("degraded", speaker.status.c_str());
    TEST_ASSERT_TRUE(speaker.health_reason.find("500") != std::string::npos);
}

int main(int argc, char** argv) {
    UNITY_BEGIN();
    RUN_TEST(test_speaker_test_connect_succeeds_against_fake_speaker);
    RUN_TEST(test_speaker_test_connect_marks_degraded_on_failure);
    RUN_TEST(test_speaker_play_sends_isapi_command);
    RUN_TEST(test_speaker_play_marks_degraded_on_failure);
    return UNITY_END();
}
