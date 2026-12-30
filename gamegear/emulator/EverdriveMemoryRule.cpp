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

#include <string.h>
#include "EverdriveMemoryRule.h"
#include "Memory.h"
#include "Cartridge.h"
#include "Input.h"
#include "Video.h"
#include "common.h"

static const int kFlashSize = 0x100000;
static const int kSaveSize = 0x8000;

EverdriveMemoryRule::EverdriveMemoryRule(Memory* pMemory, Cartridge* pCartridge, Input* pInput, Video* pVideo) : MemoryRule(pMemory, pCartridge, pInput)
{
    m_pVideo = pVideo;
    m_flash = new u8[kFlashSize];
    m_save = new u8[kSaveSize];
    m_save_changed = false;
    Reset();
}

EverdriveMemoryRule::~EverdriveMemoryRule()
{
    StoreMemory();
    SafeDeleteArray(m_flash);
    SafeDeleteArray(m_save);
}

// The menu, with a .card file next to it. Without that file the menu runs in its demo mode, as in any emulator.
bool EverdriveMemoryRule::IsMenu(const u8* rom, int size, const char* path)
{
    static const char name[] = "GGEDXDP";
    if (!rom || (size > kFlashSize) || !EverdriveCard::HasSettings(path))
        return false;
    for (int i = 0; i + 7 <= size; i++)
    {
        if (memcmp(rom + i, name, 7) == 0)
            return true;
    }
    return false;
}

void EverdriveMemoryRule::Reset()
{
    StoreMemory();                              // of the card that was in use until now
    memset(m_flash, 0xFF, kFlashSize);
    memset(m_save, 0x00, kSaveSize);
    for (int i = 0; i < 3; i++)
    {
        m_bank[i] = (u8)i;
        m_system[i] = false;
        m_key[i] = 0;
    }
    m_save_page = -1;
    m_config = 0x20;
    m_unlocked = false;
    m_sms_mode = false;
    m_game_running = false;
    m_spi = 0xFF;
    m_flash_state = FlashRead;
    m_bypass = false;
    m_flash_changed = false;
    m_save_changed = false;
    m_save_wait = 0;
    m_card.Close();

    if (m_pCartridge->IsReady() && (m_pCartridge->GetType() == Cartridge::CartridgeEverdriveMapper))
    {
        memcpy(m_flash, m_pCartridge->GetROM(), m_pCartridge->GetROMSize());
        m_card.Open(m_pCartridge->GetFilePath());
        LoadMemory();
    }
}

void EverdriveMemoryRule::LoadMemory()
{
    if (m_card.MemoryFile().empty())
        return;
    FILE* file = fopen_utf8(m_card.MemoryFile().c_str(), "rb");
    if (!file)
        return;
    if (fread(m_save, 1, kSaveSize, file) != (size_t)kSaveSize)
    {
        Error("EverDrive: %s is not a save memory file; starting with empty memory", m_card.MemoryFile().c_str());
        memset(m_save, 0x00, kSaveSize);
    }
    fclose(file);
}

void EverdriveMemoryRule::StoreMemory()
{
    if (!m_save_changed || m_card.MemoryFile().empty())
        return;
    std::string path = m_card.MemoryFile(), temporary = path + ".new";
    FILE* file = fopen_utf8(temporary.c_str(), "wb");
    bool good = file && (fwrite(m_save, 1, kSaveSize, file) == (size_t)kSaveSize);
    if (file && (fclose(file) != 0))
        good = false;
    if (!good || !rename_file_utf8(temporary.c_str(), path.c_str()))
        Error("EverDrive: %s could not be written", path.c_str());
    m_save_changed = false;
}

void EverdriveMemoryRule::EndFrame()
{
    if (m_flash_changed && m_game_running)
    {
        m_flash_changed = false;
        m_pMemory->ResetDisassemblerRecords();
    }
    if (m_save_changed && (++m_save_wait >= 120))
    {
        m_save_wait = 0;
        StoreMemory();
    }
}

void EverdriveMemoryRule::SetSMSMode(bool enabled)
{
    m_sms_mode = enabled;
    m_pCartridge->SetGameGearSMSMode(enabled);
    m_pVideo->SetGameGearSMSMode(enabled);
    m_pInput->SetGameGearSMSMode(enabled);
}

u8 EverdriveMemoryRule::PerformRead(u16 address)
{
    if (address >= 0xC000)
        return (m_unlocked && (address == 0xFFF8)) ? m_config : m_pMemory->Retrieve(address);

    if (m_unlocked && (address >= 0x7F00) && (address <= 0x7F03))
    {
        switch (address)
        {
            case 0x7F00:
                return m_spi;
            case 0x7F01:
                return m_sms_mode ? 0x08 : 0x00;    // never busy
            case 0x7F03:
                return 3;                           // version of the cartridge's logic
        }
    }

    int slot = address >> 14;
    if ((slot == 2) && (m_save_page >= 0))
        return m_save[(m_save_page * 0x4000) + (address & 0x3FFF)];
    if (m_system[slot])
        return 0x76;
    if (!m_unlocked && (address < 0x400) && !(m_config & 0x08))
        return m_flash[address];
    return m_flash[((m_bank[slot] & 0x3F) * 0x4000) + (address & 0x3FFF)];
}

void EverdriveMemoryRule::PerformWrite(u16 address, u8 value)
{
    if (address >= 0xC000)
    {
        m_pMemory->Load(address, value);
        m_pMemory->Load((address < 0xE000) ? address + 0x2000 : address - 0x2000, value);
        if (address >= 0xFFF8)
            WriteRegister(address, value);
        return;
    }

    if (m_unlocked && (address == 0x7F00))
    {
        m_spi = m_card.Exchange(value);
        return;
    }
    if ((address >= 0x8000) && (m_save_page >= 0))
    {
        m_save[(m_save_page * 0x4000) + (address & 0x3FFF)] = value;
        m_save_changed = true;
        return;
    }
    if (m_unlocked)
    {
        if (address >= 0x8000)
            WriteFlash(address, value);
        return;
    }
    if ((m_config & 0x08) && ((address & 0x3FFF) == 0))
    {
        m_bank[address >> 14] = value;              // Codemasters mapper
        TraceMapperEvent(TRACE_MAPPER_ROM, address, value);
    }
}

void EverdriveMemoryRule::WriteRegister(u16 address, u8 value)
{
    bool codemasters = !m_unlocked && (m_config & 0x08);

    switch (address)
    {
        case 0xFFF8:
            if (m_unlocked)
            {
                m_config = value;
                if (((value & 0x40) != 0) != m_sms_mode)
                    SetSMSMode((value & 0x40) != 0);
            }
            break;
        case 0xFFF9:
            m_key[0] = m_key[1];
            m_key[1] = m_key[2];
            m_key[2] = value;
            if (memcmp(m_key, "REN", 3) == 0)
                m_unlocked = true;
            else if ((value == 0) && m_unlocked && ((m_config & 0x20) || (m_config == 0)))
            {
                m_unlocked = false;
                if (m_flash_changed)
                    m_game_running = true;
            }
            break;
        case 0xFFFA:
        case 0xFFFB:
            if (m_unlocked)
                m_system[address - 0xFFFA] = !(value & 0x02);
            break;
        case 0xFFFC:
            if (!codemasters)
                m_save_page = (value & 0x08) ? ((value >> 2) & 0x01) : -1;
            if (m_unlocked)
                m_system[2] = !(value & 0x02);
            break;
        default:
            if (!codemasters)
            {
                m_bank[address - 0xFFFD] = value;
                TraceMapperEvent(TRACE_MAPPER_ROM, address, value);
            }
            break;
    }
}

void EverdriveMemoryRule::WriteFlash(u16 address, u8 value)
{
    if (m_system[2])
    {
        Log("EverDrive: write to the system area ignored, $%X %X", address, value);
        return;
    }
    int offset = ((m_bank[2] & 0x3F) * 0x4000) + (address & 0x3FFF);
    int low = address & 0xFFF;

    switch (m_flash_state)
    {
        case FlashProgram:
            m_flash[offset] &= value;
            m_flash_changed = true;
            m_flash_state = m_bypass ? FlashBypass : FlashRead;
            return;
        case FlashBypass:
            if (value == 0xA0)
                m_flash_state = FlashProgram;
            else if (value == 0x90)
                m_flash_state = FlashBypassExit;
            return;
        case FlashBypassExit:
            m_bypass = false;
            m_flash_state = FlashRead;
            return;
        case FlashUnlock1:
            m_flash_state = ((low == 0x555) && (value == 0x55)) ? FlashUnlock2 : FlashRead;
            return;
        case FlashUnlock2:
            if ((low == 0xAAA) && (value == 0x80))
                m_flash_state = FlashErase;
            else if ((low == 0xAAA) && (value == 0xA0))
                m_flash_state = FlashProgram;
            else if ((low == 0xAAA) && (value == 0x20))
            {
                m_bypass = true;
                m_flash_state = FlashBypass;
            }
            else
                m_flash_state = FlashRead;
            return;
        case FlashErase1:
            m_flash_state = ((low == 0x555) && (value == 0x55)) ? FlashErase2 : FlashRead;
            return;
        case FlashErase2:
        case FlashErasing:
            if (value == 0x30)
            {
                memset(m_flash + (offset & ~0x1FFF), 0xFF, 0x2000);
                m_flash_changed = true;
                m_flash_state = FlashErasing;
                return;
            }
            break;
        default:
            break;
    }

    if ((low == 0xAAA) && (value == 0xAA))
        m_flash_state = (m_flash_state == FlashErase) ? FlashErase1 : FlashUnlock1;
    else
    {
        if (value != 0xF0)
            Log("EverDrive: unexpected flash command, $%X %X", address, value);
        m_flash_state = FlashRead;
    }
}

u8* EverdriveMemoryRule::GetPage(int index)
{
    if ((index < 0) || (index > 2))
        return NULL;
    if ((index == 2) && (m_save_page >= 0))
        return m_save + (m_save_page * 0x4000);
    return m_flash + ((m_bank[index] & 0x3F) * 0x4000);
}

int EverdriveMemoryRule::GetBank(int index)
{
    return ((index < 0) || (index > 2)) ? 0 : (m_bank[index] & 0x3F);
}

size_t EverdriveMemoryRule::GetCartRamSize()
{
    return kSaveSize;
}

u8* EverdriveMemoryRule::GetCartRam()
{
    return m_save;
}

// Only while a game is running: a state in the middle of the menu could stop half way through a card command.
bool EverdriveMemoryRule::CanSaveState() const
{
    return m_game_running && !m_unlocked;
}

void EverdriveMemoryRule::SaveState(std::ostream& stream)
{
    u8 page = (u8)(m_save_page + 1);
    stream.write(reinterpret_cast<const char*> (m_flash), kFlashSize);
    stream.write(reinterpret_cast<const char*> (m_save), kSaveSize);
    stream.write(reinterpret_cast<const char*> (m_bank), 3);
    stream.write(reinterpret_cast<const char*> (&page), 1);
    stream.write(reinterpret_cast<const char*> (&m_config), 1);
}

void EverdriveMemoryRule::LoadState(std::istream& stream, int)
{
    u8 page = 0;
    stream.read(reinterpret_cast<char*> (m_flash), kFlashSize);
    stream.read(reinterpret_cast<char*> (m_save), kSaveSize);
    stream.read(reinterpret_cast<char*> (m_bank), 3);
    stream.read(reinterpret_cast<char*> (&page), 1);
    stream.read(reinterpret_cast<char*> (&m_config), 1);
    m_save_page = (page > 2) ? -1 : (int)page - 1;
    m_system[0] = m_system[1] = m_system[2] = false;
    m_unlocked = false;
    m_bypass = false;
    m_flash_state = FlashRead;
    m_game_running = true;
    m_flash_changed = true;
    m_save_changed = true;
    m_card.ResetBus();
    SetSMSMode((m_config & 0x40) != 0);
}
