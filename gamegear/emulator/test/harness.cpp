// harness ROM SCRIPT OUTDIR : script lines "frames N" | "press KEYS HOLD" | "shot NAME" | "reset" | "wait_sms" | "save"/"load" | "peek ADDR"
#include <stdio.h>
#include <stdlib.h>
#include <string>
#include <fstream>
#include <sstream>
#include <vector>
#include "gearsystem.h"
bool g_mcp_stdio_mode = false;
int main(int c, char** v)
{
    GearsystemCore core; core.Init();
    Cartridge::ForceConfiguration cfg; cfg.region = Cartridge::CartridgeUnknownRegion; cfg.system = Cartridge::CartridgeUnknownSystem; cfg.type = Cartridge::CartridgeNotSupported; cfg.zone = Cartridge::CartridgeUnknownZone;
    if (!core.LoadROM(v[1], &cfg)) { puts("load failed"); return 1; }
    std::vector<u8> fb(512 * 512 * 4); std::vector<s16> audio(65536); int samples = 0; long frame = 0; long sound = 0;
    auto run = [&](int n) { while (n--) { core.RunToVBlank(&fb[0], &audio[0], &samples); frame++; for (int i = 0; i < samples; i++) if (audio[i] > 300 || audio[i] < -300) { sound++; break; } } };
    std::ifstream in(v[2]); std::string line;
    while (std::getline(in, line)) {
        std::istringstream s(line); std::string op, a; int n = 0; s >> op;
        if (op == "frames") { s >> n; run(n); }
        else if (op == "press") {
            s >> a; s >> n; if (!n) n = 4; std::vector<GS_Keys> k;
            for (char ch : a) k.push_back(ch == 'U' ? Key_Up : ch == 'D' ? Key_Down : ch == 'L' ? Key_Left : ch == 'R' ? Key_Right : ch == '1' ? Key_1 : ch == '2' ? Key_2 : Key_Start);
            for (auto x : k) core.KeyPressed(Joypad_1, x);
            run(n); for (auto x : k) core.KeyReleased(Joypad_1, x); run(12);
        }
        else if (op == "shot") {
            s >> a; GS_RuntimeInfo r; core.GetRuntimeInfo(r); std::string p = std::string(v[3]) + "/" + a + ".ppm"; FILE* f = fopen(p.c_str(), "wb");
            fprintf(f, "P6 %d %d 255\n", r.screen_width, r.screen_height);
            for (int i = 0; i < r.screen_width * r.screen_height; i++) fwrite(&fb[i * 4], 1, 3, f);
            fclose(f); printf("shot %s %dx%d frame %ld sms=%d sound frames %ld\n", a.c_str(), r.screen_width, r.screen_height, frame, core.GetCartridge()->IsGameGearInSMSMode(), sound); sound = 0;
        }
        else if (op == "until") { int adr = 0, val = 0, max = 0; s >> std::hex >> adr >> val >> std::dec >> max; long f0 = frame; while (core.GetMemory()->Retrieve(adr) != val && max--) run(1); printf("until %04X=%02X: %02X after %ld frames\n", adr, val, core.GetMemory()->Retrieve(adr), frame - f0); }
        else if (op == "peek") { int adr = 0; s >> std::hex >> adr >> std::dec >> n; if (!n) n = 1; printf("peek %04X:", adr); for (int i = 0; i < n; i++) printf(" %02X", core.GetMemory()->Retrieve(adr + i)); puts(""); }
        else if (op == "reset") core.ResetROM(&cfg);
        else if (op == "save") printf("save state %d\n", core.SaveState((const char*)NULL, 1, true));
        else if (op == "load") printf("load state %d\n", core.LoadState((const char*)NULL, 1));
        else if (op == "flash") { s >> a; MemoryRule* r = core.GetMemory()->GetCurrentRule(); FILE* f = fopen((std::string(v[3]) + "/" + a).c_str(), "wb"); fwrite(r->GetPage(0) - r->GetBank(0) * 0x4000, 1, 0x100000, f); fclose(f); }
        else if (op == "running") { s >> n; long f0 = frame; while (n-- && !(core.GetMemory()->Retrieve(0xC000) == 0x2B || core.GetProcessor()->GetState()->PC->GetValue() < 0xC000)) run(1); printf("running after %ld frames\n", frame - f0); }
        else if (op == "pc") printf("pc %04X\n", core.GetProcessor()->GetState()->PC->GetValue());
    }
    fflush(stdout);
}
