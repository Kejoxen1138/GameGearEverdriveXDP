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

#ifndef EVERDRIVECARD_H
#define	EVERDRIVECARD_H

// The cartridge's SD card, made from ordinary folders. The folders are shown to the Game Gear as one FAT32 card and are
// never written to: when the Game Gear changes a file, the changed copy goes to a separate folder and is used from then on.
//
// Which folders is written in a text file next to the menu ROM, with the same name and the extension .card:
//   changes=folder for changed files
//   memory=file for the cartridge's save memory
//   folder=card files        (one line for each folder; where two have the same file, the first one counts)

#include <deque>
#include <map>
#include <string>
#include <utility>
#include <vector>
#include "definitions.h"

class EverdriveCard
{
public:
    EverdriveCard();
    ~EverdriveCard();
    static bool HasSettings(const char* rom_path);
    bool Open(const char* rom_path);
    void Close();
    bool IsOpen() const { return !m_nodes.empty(); }
    const std::string& MemoryFile() const { return m_memory_file; }
    u8 Exchange(u8 value);
    void ResetBus();
    bool ReadSector(u32 lba, u8* out);
    bool WriteSector(u32 lba, const u8* in);

private:
    struct Node
    {
        std::string name;
        std::string relative;
        int layer;
        bool directory;
        u32 size;
        u32 cluster;
        u32 clusters;
        u32 parent;
        std::vector<u32> children;
        std::vector<u8> data;
    };

    static std::string SettingsPath(const char* rom_path);
    std::string PathOf(const Node& node) const;
    void ReadFolders(u32 index, int depth);
    void Layout();
    void WriteEntries(Node& node);
    const Node* NodeAt(u32 cluster) const;
    bool CopyToChanges(Node& node);
    void CloseFile();
    void Command(u8 command, u32 argument);
    void QueueBlock(u32 lba);

    std::vector<std::string> m_layers;          // [0] is the folder for changes
    std::string m_memory_file;
    std::vector<Node> m_nodes;                  // [0] is the root
    std::vector<u32> m_order;                   // nodes that have clusters, by first cluster
    std::map<u32, std::vector<u8> > m_other;    // written sectors that belong to no file; forgotten at power-off
    u32 m_next_cluster;
    u32 m_total_clusters;
    u32 m_fat_sectors;
    u32 m_data;
    FILE* m_file;
    const Node* m_file_node;

    std::deque<u8> m_out;
    std::vector<u8> m_command;
    std::vector<u8> m_write;
    bool m_application_command;
    bool m_writing;
    bool m_receiving;
    bool m_multiple;
    u32 m_multiple_lba;
    u32 m_write_lba;
};

#endif	/* EVERDRIVECARD_H */
