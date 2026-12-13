#include "tutor_feed.h"

#include <cstring>

#include <freertos/FreeRTOS.h>
#include <freertos/task.h>
#include <esp_log.h>
#include <esp_http_client.h>
#include <esp_heap_caps.h>
#include <esp_crt_bundle.h>
#include <esp_timer.h>
#include <cJSON.h>

#include "application.h"
#include "display/display.h"
#include "board.h"
#include "wifi_station.h"
#include "xiaoban_display.h"
#include "config.h"
#include "tutor_glyph.h"

#define TAG "TutorFeed"

#include "xiaoban_lan.h"
#include "settings.h"
#include "system_info.h"
#include "esp_random.h"
#include "esp_netif.h"
#include "mbedtls/md.h"
#include <lwip/sockets.h>
#include <mutex>
#include <atomic>

namespace xiaoban_lan {
namespace {
std::mutex guard;
std::string host;
int latency = -1;
std::atomic<unsigned> generation{0};
constexpr uint16_t port = 38088;

std::string Hex(const uint8_t* bytes, size_t n) {
    static constexpr char digits[] = "0123456789abcdef";
    std::string out;
    for (size_t i=0; i<n; ++i) {
        out += digits[bytes[i] >> 4];
        out += digits[bytes[i] & 15];
    }
    return out;
}

std::string Discover(const esp_netif_ip_info_t& net) {
    Settings prefs("xiaoban");
    auto key = prefs.GetString("kg_proof","");
    if (key.empty()) key = CONFIG_XIAOBAN_KG_PROOF;
    if (key.empty()) return {};
    uint8_t random[16];
    esp_fill_random(random,sizeof(random));
    auto query = "XB1 " + SystemInfo::GetMacAddress() + " " + Hex(random,sizeof(random));
    int fd = socket(AF_INET,SOCK_DGRAM,IPPROTO_UDP);
    if (fd<0) return {};
    int yes=1;
    setsockopt(fd,SOL_SOCKET,SO_BROADCAST,&yes,sizeof(yes));
    timeval timeout{0,300000};
    setsockopt(fd,SOL_SOCKET,SO_RCVTIMEO,&timeout,sizeof(timeout));
    auto nearby=[&](uint32_t ip) {
        return ip && ip!=net.ip.addr && (ip & net.netmask.addr)==(net.ip.addr & net.netmask.addr);
    };
    auto send=[&](uint32_t ip,uint16_t dest,const void* data,size_t size) {
        sockaddr_in to{};
        to.sin_family=AF_INET; to.sin_port=htons(dest); to.sin_addr.s_addr=ip;
        sendto(fd,data,size,0,reinterpret_cast<sockaddr*>(&to),sizeof(to));
    };
    // Legacy unicast mDNS query. Only a signed reply below can establish a host.
    const uint8_t dns[]={random[0],random[1],0,0,0,1,0,0,0,0,0,0,
        7,'x','i','a','o','b','a','n',5,'l','o','c','a','l',0,0,1,0x80,1};
    send(inet_addr("224.0.0.251"),5353,dns,sizeof(dns));
    char buf[512];
    sockaddr_in from{};
    socklen_t len=sizeof(from);
    int n=recvfrom(fd,buf,sizeof(buf),0,reinterpret_cast<sockaddr*>(&from),&len);
    if (n>=32 && from.sin_port==htons(5353) && nearby(from.sin_addr.s_addr) &&
        !memcmp(buf,dns,2) && (buf[2]&0x80)) {
        send(from.sin_addr.s_addr,port,query.data(),query.size());
    }
    std::string found;
    for (int i=0;i<5 && found.empty();++i) {
        if (i==0 && n<0) continue;
        if (i==1) send(net.ip.addr | ~net.netmask.addr,port,query.data(),query.size());
        if (i==2) {
            auto cached=inet_addr(prefs.GetString("lan_ip","").c_str());
            if (nearby(cached) && cached!=INADDR_NONE) send(cached,port,query.data(),query.size());
            send(INADDR_BROADCAST,port,query.data(),query.size());
        }
        n=recvfrom(fd,buf,sizeof(buf),0,reinterpret_cast<sockaddr*>(&from),&len);
        if (n<64 || from.sin_port!=htons(port) || !nearby(from.sin_addr.s_addr)) continue;
        char address[INET_ADDRSTRLEN];
        if (!inet_ntop(AF_INET,&from.sin_addr,address,sizeof(address))) continue;
        auto prefix=query+" "+address;
        uint8_t mac[32];
        if (mbedtls_md_hmac(mbedtls_md_info_from_type(MBEDTLS_MD_SHA256),
            reinterpret_cast<const uint8_t*>(key.data()),key.size(),
            reinterpret_cast<const uint8_t*>(prefix.data()),prefix.size(),mac)==0 &&
            std::string(buf,n)==prefix+" "+Hex(mac,sizeof(mac))) found=address;
    }
    close(fd);
    return found;
}
}

std::string Host() {
    std::lock_guard<std::mutex> lock(guard);
    return host;
}
void Reset() {
    std::lock_guard<std::mutex> lock(guard);
    ++generation;
    host.clear(); latency=-1;
}
void Poll() {
    static uint32_t previous=0;
    static int64_t verified=0;
    esp_netif_ip_info_t net{};
    auto* iface=esp_netif_get_handle_from_ifkey("WIFI_STA_DEF");
    if (!iface || esp_netif_get_ip_info(iface,&net)!=ESP_OK || !net.ip.addr) {
        Reset(); return;
    }
    if (previous!=net.ip.addr) { Reset(); previous=net.ip.addr; }
    if (!Host().empty() && esp_timer_get_time()-verified<60000000LL) return;
    unsigned version=generation.load();
    auto candidate=Discover(net);
    std::lock_guard<std::mutex> lock(guard);
    if (version!=generation.load()) return;
    if (candidate.empty()) {
        if (esp_timer_get_time()-verified>120000000LL) { host.clear(); latency=-1; }
        return;
    }
    verified=esp_timer_get_time();
    if (candidate!=host) {
        host=candidate; latency=-1;
        ESP_LOGI("XiaobanLAN","Verified server %s",host.c_str());
    }
}
void Report(bool online,int ms) {
    static int failures=0;
    if (!online) {
        if (++failures>=2) { Reset(); failures=0; }
        return;
    }
    failures=0;
    auto ip=Host();
    if (ip.empty()) return;
    Settings prefs("xiaoban",true);
    if (prefs.GetString("lan_ip","")!=ip) prefs.SetString("lan_ip",ip);
    std::lock_guard<std::mutex> lock(guard);
    latency=ms;
}
std::string Status() {
    std::lock_guard<std::mutex> lock(guard);
    if (host.empty()) return "正在搜索服务器";
    return host+(latency<0 ? "  连接中" : "  "+std::to_string(latency)+" ms");
}
}

#define CARD_BYTES ((DISPLAY_WIDTH / 8) * DISPLAY_HEIGHT)

/* 断网或复位后，服务端可能仍挂着上一次的字卡（card=1），而旧固件在开机时
 * 无条件重放这张卡，于是每次重启都会在 4 秒后把认读界面盖回来，且只有服务端
 * 改 rev 才会消失——表现就是"卡在认读界面、怎么重启都没用"。
 * 现在字卡只跟随会话状态：只在连服务器/聆听/播报时显示，设备回到待机
 * CARD_IDLE_HOLD_US 后收回；开机时设备是待机态，残留字卡一律不显示。 */
#define CARD_IDLE_HOLD_US (15LL * 1000 * 1000)

static XiaobanDisplay* s_display = nullptr;
static uint8_t s_card[CARD_BYTES];
static int s_rev = -1;            /* 已处理过的服务端版本（含被丢弃的） */
static bool s_shown = false;      /* 字卡当前是否在屏上 */
static int64_t s_inactive_since_us = 0;

/* 会话活动 = 已连上服务器、正在聆听或正在播报。待机/启动阶段不算。 */
static bool IsSessionActive() {
    switch (Application::GetInstance().GetDeviceState()) {
        case kDeviceStateConnecting:
        case kDeviceStateListening:
        case kDeviceStateSpeaking:
            return true;
        default:
            return false;
    }
}

static int HttpGet(const char* url, uint8_t* buf, int max_len, const char* device_id = nullptr) {
    esp_http_client_config_t cfg = {};
    cfg.url = url;
    cfg.crt_bundle_attach = esp_crt_bundle_attach;
    cfg.timeout_ms = device_id ? 2200 : 8000;
    cfg.buffer_size = 2048;
    esp_http_client_handle_t client = esp_http_client_init(&cfg);
    if (client == nullptr) {
        return -1;
    }
    if (device_id != nullptr) {
        esp_http_client_set_header(client, "X-Xiaoban-Debug-Device", device_id);
    }
    if (esp_http_client_open(client, 0) != ESP_OK) {
        esp_http_client_cleanup(client);
        return -2;
    }
    esp_http_client_fetch_headers(client);
    if (esp_http_client_get_status_code(client) != 200) {
        esp_http_client_close(client);
        esp_http_client_cleanup(client);
        return -1;
    }
    int total = 0;
    while (total < max_len) {
        int r = esp_http_client_read(client, (char*)buf + total, max_len - total);
        if (r <= 0) {
            break;
        }
        total += r;
    }
    esp_http_client_close(client);
    esp_http_client_cleanup(client);
    return total;
}

static bool ApplyCard(const char* url) {
    constexpr int extended_bytes = CARD_BYTES + tutor_glyph::kMagicBytes + tutor_glyph::kMaskBytes;
    static auto* extended = static_cast<uint8_t*>(heap_caps_malloc(extended_bytes + 1, MALLOC_CAP_SPIRAM));
    auto* bits = extended ? extended : s_card;
    const std::string card_url(url);
    if (card_url.find("&kind=english_figure") != std::string::npos) {
        constexpr int size = XiaobanDisplay::EnglishFigureBytes;
        static auto* pixels = static_cast<uint8_t*>(heap_caps_malloc(size + 1, MALLOC_CAP_SPIRAM));
        if (!pixels || HttpGet(url, pixels, size + 1) != size) return false;
        DisplayLockGuard guard(s_display);
        return s_display->ShowEnglishFigure(pixels);
    }
    const bool math_figure = card_url.find("&kind=math_figure") != std::string::npos;
    const std::string art_url = extended && !math_figure ? card_url + "&glyph=a4" : card_url;
    const int n = HttpGet(art_url.c_str(), bits, extended ? extended_bytes + 1 : CARD_BYTES);
    if (n < CARD_BYTES) {
        ESP_LOGW(TAG, "card download short: %d", n);
        return false;
    }
    const uint8_t* gray = n == extended_bytes &&
        std::memcmp(bits + CARD_BYTES, tutor_glyph::kMagic, tutor_glyph::kMagicBytes) == 0
        ? bits + CARD_BYTES + tutor_glyph::kMagicBytes : nullptr;
    DisplayLockGuard guard(s_display);
    if (!s_display->ShowTutorCard(bits, gray, math_figure)) return false;
    ESP_LOGI(TAG, "card shown");
    return true;
}

static void HideCard() {
    DisplayLockGuard guard(s_display);
    s_display->HideTutorCard();
}

static void Task(void* arg) {
    vTaskDelay(pdMS_TO_TICKS(800));
    char json[1024];
    const auto device_id = Board::GetInstance().GetUuid();
    std::string last_debug_id;
    int64_t last_debug_poll_us = 0;
    while (true) {
        const bool active = IsSessionActive();
        const int64_t now_us = esp_timer_get_time();
        if (active) {
            s_inactive_since_us = 0;
        } else if (s_inactive_since_us == 0) {
            s_inactive_since_us = now_us;
        }

        /* 会话结束（含断网被踢回待机）后把字卡收回，避免停在认读界面 */
        if (s_shown && !active && s_inactive_since_us != 0 &&
            now_us - s_inactive_since_us > CARD_IDLE_HOLD_US) {
            HideCard();
            s_shown = false;
            ESP_LOGI(TAG, "card hidden: back to standby");
        }

        if (WifiStation::GetInstance().IsConnected()) {
            xiaoban_lan::Poll();
            auto ip = xiaoban_lan::Host();
            if (ip.empty()) { vTaskDelay(pdMS_TO_TICKS(750)); continue; }
            auto base = "http://" + ip + ":8088";
            auto start = esp_timer_get_time();
            int n = HttpGet((base+"/xiaoban/api/display.json").c_str(), (uint8_t*)json, sizeof(json) - 1, device_id.c_str());
            xiaoban_lan::Report(n>0, (esp_timer_get_time()-start)/1000);
            if (n > 0) {
                json[n] = 0;
                cJSON* root = cJSON_Parse(json);
                if (root != nullptr) {
                    const auto* debug_id = cJSON_GetObjectItem(root, "debug_id");
                    const bool debug_pending = cJSON_IsString(debug_id) &&
                                               std::strlen(debug_id->valuestring) == 32;
                    if (debug_pending &&
                        (last_debug_id != debug_id->valuestring ||
                         now_us - last_debug_poll_us >= 6LL * 1000 * 1000)) {
                        if (last_debug_id != debug_id->valuestring) {
                            DisplayLockGuard guard(s_display);
                            s_display->PrepareTutorDebug();
                        }
                        last_debug_id = debug_id->valuestring;
                        last_debug_poll_us = now_us;
                        Application::GetInstance().InvokeTutorDebug(last_debug_id);
                    }
                    cJSON* jrev = cJSON_GetObjectItem(root, "rev");
                    cJSON* jcard = cJSON_GetObjectItem(root, "card");
                    cJSON* jurl = cJSON_GetObjectItem(root, "card_url");
                    int rev = cJSON_IsNumber(jrev) ? jrev->valueint : 0;
                    bool card = cJSON_IsNumber(jcard) && jcard->valueint != 0;
                    // An unclaimed debug request still carries the formal lesson's display.
                    const bool formal_fallback = active && s_rev < -1 && rev >= 0 && card;
                    if (cJSON_IsNumber(jrev) && cJSON_IsNumber(jcard) && rev != s_rev &&
                        !debug_pending && !formal_fallback) {
                        if (!card) {
                            if (s_shown) {
                                HideCard();
                                s_shown = false;
                            }
                            s_rev = rev;
                        } else if (!active) {
                            /* 调试卡等语音通道打开，正式复习的残留卡照常忽略。 */
                            if (rev >= 0) {
                                s_rev = rev;
                                ESP_LOGW(TAG, "stale card rev=%d ignored: device idle", rev);
                            }
                        } else if (cJSON_IsString(jurl) && std::string(jurl->valuestring).starts_with(base+"/xiaoban/api/card.bin?") && ApplyCard(jurl->valuestring)) {
                            s_shown = true;
                            s_rev = rev;
                        }
                    }
                    cJSON_Delete(root);
                }
            }
        }
        if (!WifiStation::GetInstance().IsConnected()) xiaoban_lan::Reset();
        vTaskDelay(pdMS_TO_TICKS(2000));
    }
}

void TutorFeed::Start(XiaobanDisplay* display) {
    s_display = display;
    xTaskCreatePinnedToCore(Task, "tutor_feed", 8192, nullptr, 3, nullptr, 0);
}
