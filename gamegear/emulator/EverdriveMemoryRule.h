/*
 * Gearsystem - Sega Master System / Game Gear Emulator
 * EverDrive GG / Flash Gear cartridge, added for GGEDXDP in December 2026. Not part of the original Gearsystem.

 * This program is free software: you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation, either version 3 of the License, or
 * any later version.

 * This program is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
 * GNU General Public License for more details.

 * You should have received a copy of the GNU General Public License
 * along with this program.  If not, see http://www.gnu.org/licenses/
 *
 */

#ifndef EVERDRIVEMEMORYRULE_H
#define	EVERDRIVEMEMORYRULE_H

// EverDrive GG v1 / Flash Gear as the GGEDXDP menu uses it: 1 MB of game flash, two 16 KB pages of save memory, the
// registers at $FFF8-$FFFF and $7F00-$7F03, and an SD card. The cartridge's own 128 KB system area is left empty: at
// power-on or reset the menu is put in the game flash, which on a real cartridge is done by its own system.
// Made from the menu's own description of the hardware (docs/hardware.md). It has not been compared with a real cartridge.

#include "MemoryRule.h"
#include "EverdriveCard.h"

class Video;

class EverdriveMemoryRule : public MemoryRule
{
public:
    EverdriveMemoryRule(Memory* pMemory, Cartridge* pCartridge, Input* pInput, Video* pVideo);
    virtual ~EverdriveMemoryRule();
    static bool IsMenu(const u8* rom, int size, const char* path);
    virtual u8 PerformRead(u16 address);
    virtual void PerformWrite(u16 address, u8 value);
    virtual void Reset();
    virtual u8* GetPage(int index);
    virtual int GetBank(int index);
    virtual size_t GetCartRamSize();
    virtual u8* GetCartRam();
    virtual void SaveState(std::ostream& stream);
    virtual void LoadState(std::istream& stream, int version);
    bool CanSaveState() const;
    void EndFrame();

private:
    enum FlashState
    {
        FlashRead, FlashUnlock1, FlashUnlock2, FlashErase, FlashErase1, FlashErase2, FlashErasing,
        FlashProgram, FlashBypass, FlashBypassExit
    };

    void WriteRegister(u16 address, u8 value);
    void WriteFlash(u16 address, u8 value);
    void SetSMSMode(bool enabled);
    void LoadMemory();
    void StoreMemory();

    Video* m_pVideo;
    EverdriveCard m_card;
    u8* m_flash;
    u8* m_save;
    u8 m_bank[3];
    bool m_system[3];
    int m_save_page;
    u8 m_config;
    u8 m_key[3];
    bool m_unlocked;
    bool m_sms_mode;
    bool m_game_running;
    u8 m_spi;
    FlashState m_flash_state;
    bool m_bypass;
    bool m_flash_changed;
    bool m_save_changed;
    int m_save_wait;
};

#endif	/* EVERDRIVEMEMORYRULE_H */
