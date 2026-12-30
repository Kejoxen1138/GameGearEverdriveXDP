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

#include <algorithm>
#include <fstream>
#include <set>
#include <string.h>
#if defined(_WIN32)
#include <windows.h>
#else
#include <dirent.h>
#include <sys/stat.h>
#endif
#include "EverdriveCard.h"
#include "common.h"
#include "log.h"

static const u32 kStart = 8192;                 // the partition starts here, as on a card formatted by the usual tools
static const u32 kReserved = 32;
static const u32 kPerCluster = 64;              // 32 KB
static const u32 kClusterBytes = kPerCluster * 512;
static const u16 kDate = (u16)(((2026 - 1980) << 9) | (1 << 5) | 1);

struct FolderItem
{
    std::string name;
    bool directory;
    u64 size;
};

static void Put16(u8* p, u32 v) { p[0] = v & 0xFF; p[1] = (v >> 8) & 0xFF; }
static void Put32(u8* p, u32 v) { Put16(p, v & 0xFFFF); Put16(p + 2, v >> 16); }

static std::string Lower(const std::string& s)
{
    std::string r = s;
    for (size_t i = 0; i < r.size(); i++)
        if ((r[i] >= 'A') && (r[i] <= 'Z'))
            r[i] = (char)(r[i] + 32);
    return r;
}

static bool IsAbsolute(const std::string& p)
{
    return !p.empty() && ((p[0] == '/') || (p[0] == '\\') || ((p.size() > 1) && (p[1] == ':')));
}

static std::string Join(const std::string& a, const std::string& b)
{
    if (a.empty() || b.empty())
        return a + b;
    char last = a[a.size() - 1];
    return ((last == '/') || (last == '\\')) ? a + b : a + "/" + b;
}

// Windows only takes paths of more than 260 letters in this form.
static std::string Long(const std::string& path)
{
#if defined(_WIN32)
    if (path.compare(0, 4, "\\\\?\\") == 0)
        return path;
    WCHAR full[4096];
    DWORD length = GetFullPathNameW(utf8_to_wstring(path.c_str()).c_str(), 4096, full, NULL);
    char out[12288];
    if ((length == 0) || (length >= 4096) || (WideCharToMultiByte(CP_UTF8, 0, full, -1, out, sizeof(out), NULL, NULL) <= 0))
        return path;
    std::string p = out;
    return (p.compare(0, 2, "\\\\") == 0) ? "\\\\?\\UNC" + p.substr(1) : "\\\\?\\" + p;
#else
    return path;
#endif
}

static std::vector<FolderItem> ListFolder(const std::string& path)
{
    std::vector<FolderItem> items;
#if defined(_WIN32)
    WIN32_FIND_DATAW found;
    HANDLE handle = FindFirstFileW(utf8_to_wstring(Long(Join(path, "*")).c_str()).c_str(), &found);
    if (handle == INVALID_HANDLE_VALUE)
        return items;
    do
    {
        if ((found.cFileName[0] == L'.') || (found.dwFileAttributes & (FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM)))
            continue;
        char name[1024];
        if (WideCharToMultiByte(CP_UTF8, 0, found.cFileName, -1, name, sizeof(name), NULL, NULL) <= 0)
            continue;
        FolderItem item;
        item.name = name;
        item.directory = (found.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) != 0;
        item.size = ((u64)found.nFileSizeHigh << 32) | found.nFileSizeLow;
        items.push_back(item);
    }
    while (FindNextFileW(handle, &found));
    FindClose(handle);
#else
    DIR* dir = opendir(path.c_str());
    if (!dir)
        return items;
    while (struct dirent* entry = readdir(dir))
    {
        struct stat info;
        if ((entry->d_name[0] == '.') || (stat(Join(path, entry->d_name).c_str(), &info) != 0))
            continue;
        if (!S_ISDIR(info.st_mode) && !S_ISREG(info.st_mode))
            continue;
        FolderItem item;
        item.name = entry->d_name;
        item.directory = S_ISDIR(info.st_mode);
        item.size = (u64)info.st_size;
        items.push_back(item);
    }
    closedir(dir);
#endif
    return items;
}

// ---------------------------------------------------------------- the folders

EverdriveCard::EverdriveCard()
{
    m_file = NULL;
    m_file_node = NULL;
    Close();
}

EverdriveCard::~EverdriveCard()
{
    CloseFile();
}

std::string EverdriveCard::SettingsPath(const char* rom_path)
{
    std::string path = rom_path ? rom_path : "";
    size_t dot = path.rfind('.');
    size_t slash = path.find_last_of("/\\");
    if ((dot == std::string::npos) || ((slash != std::string::npos) && (dot < slash)))
        return "";
    return path.substr(0, dot) + ".card";
}

bool EverdriveCard::HasSettings(const char* rom_path)
{
    std::string path = SettingsPath(rom_path);
    if (path.empty())
        return false;
    std::ifstream file;
    open_ifstream_utf8(file, path.c_str(), std::ios::in | std::ios::binary);
    return file.is_open();
}

void EverdriveCard::Close()
{
    CloseFile();
    m_layers.clear();
    m_memory_file.clear();
    m_nodes.clear();
    m_order.clear();
    m_other.clear();
    m_next_cluster = 2;
    m_total_clusters = 0;
    m_fat_sectors = 0;
    m_data = 0;
    ResetBus();
}

bool EverdriveCard::Open(const char* rom_path)
{
    Close();
    std::string path = SettingsPath(rom_path);
    std::ifstream file;
    open_ifstream_utf8(file, path.c_str(), std::ios::in | std::ios::binary);
    if (path.empty() || !file.is_open())
        return false;

    size_t slash = path.find_last_of("/\\");
    std::string base = (slash == std::string::npos) ? "" : path.substr(0, slash + 1);
    std::string changes, line;
    std::vector<std::string> folders;
    while (std::getline(file, line))
    {
        if (line.compare(0, 3, "\xEF\xBB\xBF") == 0)
            line = line.substr(3);
        while (!line.empty() && ((line[line.size() - 1] == '\r') || (line[line.size() - 1] == ' ')))
            line.erase(line.size() - 1);
        size_t equals = line.find('=');
        if ((equals == std::string::npos) || (equals + 1 >= line.size()) || (line[0] == '#'))
            continue;
        std::string key = line.substr(0, equals), value = line.substr(equals + 1);
        if (!IsAbsolute(value))
            value = base + value;
        if (key == "folder") folders.push_back(value);
        else if (key == "changes") changes = value;
        else if (key == "memory") m_memory_file = value;
    }
    if (folders.empty() || changes.empty())
    {
        Error("EverDrive: %s needs a changes= line and a folder= line", path.c_str());
        return false;
    }

    m_layers.push_back(changes);
    m_layers.insert(m_layers.end(), folders.begin(), folders.end());

    Node root;
    root.layer = 1;
    root.directory = true;
    root.size = root.cluster = root.clusters = root.parent = 0;
    m_nodes.push_back(root);
    ReadFolders(0, 0);
    Layout();
    Log("EverDrive: SD card with %d files and folders, %d MB", (int)m_nodes.size() - 1, (int)(m_next_cluster / 32));
    return true;
}

std::string EverdriveCard::PathOf(const Node& node) const
{
    return Join(m_layers[node.layer], node.relative);
}

void EverdriveCard::ReadFolders(u32 index, int depth)
{
    std::string relative = m_nodes[index].relative;
    std::map<std::string, u32> names;

    // From the last folder to the first, so that the first one counts. The changes (0) come at the end.
    for (int layer = (int)m_layers.size() - 1; layer >= 0; layer--)
    {
        std::vector<FolderItem> items = ListFolder(Join(m_layers[layer], relative));
        for (size_t i = 0; i < items.size(); i++)
        {
            const FolderItem& item = items[i];
            std::string key = Lower(item.name);
            if (!item.directory && (item.size >= 0xFFFFFFFFULL))
                continue;
            std::map<std::string, u32>::iterator old = names.find(key);
            if (old != names.end())
            {
                Node& node = m_nodes[old->second];
                // A changed copy counts only while the file it was made from still has the same size.
                if (!item.directory && !node.directory && ((layer != 0) || (node.size == (u32)item.size)))
                {
                    node.layer = layer;
                    node.size = (u32)item.size;
                    node.name = item.name;
                    node.relative = Join(relative, item.name);
                }
                continue;
            }
            Node node;
            node.name = item.name;
            node.relative = Join(relative, item.name);
            node.layer = layer;
            node.directory = item.directory;
            node.size = item.directory ? 0 : (u32)item.size;
            node.cluster = node.clusters = 0;
            node.parent = index;
            names[key] = (u32)m_nodes.size();
            m_nodes.push_back(node);
        }
    }

    for (std::map<std::string, u32>::const_iterator i = names.begin(); i != names.end(); ++i)
        m_nodes[index].children.push_back(i->second);
    if (depth < 12)
    {
        for (size_t i = 0; i < m_nodes[index].children.size(); i++)
        {
            u32 child = m_nodes[index].children[i];
            if (m_nodes[child].directory)
                ReadFolders(child, depth + 1);
        }
    }
}

// ---------------------------------------------------------------- FAT32

static bool ShortChar(char c)
{
    return ((c >= 'A') && (c <= 'Z')) || ((c >= '0') && (c <= '9')) || ((c != 0) && (strchr("!#$%&'()-@^_`{}~", c) != NULL));
}

static std::string ShortPart(const std::string& s)
{
    std::string out;
    for (size_t i = 0; i < s.size(); i++)
    {
        char c = s[i];
        if ((c == ' ') || (c == '.') || (((u8)c & 0xC0) == 0x80))
            continue;
        if ((c >= 'a') && (c <= 'z'))
            c = (char)(c - 32);
        out += ShortChar(c) ? c : '_';
    }
    return out;
}

// The 8.3 name, padded to 11 letters and not yet used in this folder. exact: the whole name fits in it.
static std::string ShortName(const std::string& name, std::set<std::string>& used, bool& exact)
{
    size_t dot = name.rfind('.');
    if (dot == 0)
        dot = std::string::npos;
    std::string base = ShortPart(name.substr(0, dot));
    std::string extension = (dot == std::string::npos) ? "" : ShortPart(name.substr(dot + 1));
    std::string whole = extension.empty() ? base : base + "." + extension;
    // A short name in small letters keeps its own 8.3 name, as Windows does it, and gets a long name for the letters.
    bool fits = (base.size() <= 8) && (extension.size() <= 3) && (Lower(whole) == Lower(name));
    exact = fits && (whole == name);
    extension = extension.substr(0, 3);
    extension.resize(3, ' ');
    std::string result = base.substr(0, 8);
    result.resize(8, ' ');
    result += extension;
    for (int n = 1; (!fits && (n == 1)) || used.count(result); n++)
    {
        exact = false;
        std::string tail = "~" + std::to_string(n);
        result = base.substr(0, std::min((size_t)6, 8 - tail.size())) + tail;
        result.resize(8, ' ');
        result += extension;
        if (!used.count(result))
            break;
    }
    used.insert(result);
    return result;
}

static void PushEntry(std::vector<u8>& out, const char* name, u8 attributes, u32 cluster, u32 size)
{
    u8 e[32] = { 0 };
    memcpy(e, name, 11);
    e[11] = attributes;
    Put16(e + 16, kDate);
    Put16(e + 18, kDate);
    Put16(e + 20, cluster >> 16);
    Put16(e + 24, kDate);
    Put16(e + 26, cluster & 0xFFFF);
    Put32(e + 28, size);
    out.insert(out.end(), e, e + 32);
}

static void PushLongName(std::vector<u8>& out, const std::string& name, const std::string& short_name)
{
    std::vector<u16> text;
    size_t at = 0;
    while (at < name.size())
    {
        u32 c = utf8_decode_next(name.c_str(), name.size(), at);
        if (c >= 0x10000)
        {
            text.push_back((u16)(0xD800 + ((c - 0x10000) >> 10)));
            text.push_back((u16)(0xDC00 + ((c - 0x10000) & 0x3FF)));
        }
        else
            text.push_back((u16)c);
    }
    if (text.size() % 13)
        text.push_back(0);
    while (text.size() % 13)
        text.push_back(0xFFFF);

    u8 sum = 0;
    for (int i = 0; i < 11; i++)
        sum = (u8)(((sum & 1) << 7) + (sum >> 1) + (u8)short_name[i]);

    static const int place[13] = { 1, 3, 5, 7, 9, 14, 16, 18, 20, 22, 24, 28, 30 };
    int parts = (int)(text.size() / 13);
    for (int part = parts; part > 0; part--)
    {
        u8 e[32] = { 0 };
        e[0] = (u8)(part | ((part == parts) ? 0x40 : 0));
        e[11] = 0x0F;
        e[13] = sum;
        for (int i = 0; i < 13; i++)
            Put16(e + place[i], text[(part - 1) * 13 + i]);
        out.insert(out.end(), e, e + 32);
    }
}

void EverdriveCard::WriteEntries(Node& node)
{
    bool root = (&node == &m_nodes[0]);
    std::set<std::string> used;
    node.data.clear();
    if (root)
        PushEntry(node.data, "GGEDXDP    ", 0x08, 0, 0);
    else
    {
        PushEntry(node.data, ".          ", 0x10, node.cluster, 0);
        PushEntry(node.data, "..         ", 0x10, (node.parent == 0) ? 0 : m_nodes[node.parent].cluster, 0);
    }
    for (size_t i = 0; i < node.children.size(); i++)
    {
        const Node& child = m_nodes[node.children[i]];
        bool exact;
        std::string short_name = ShortName(child.name, used, exact);
        if (!exact)
            PushLongName(node.data, child.name, short_name);
        PushEntry(node.data, short_name.c_str(), child.directory ? 0x10 : 0x20, child.cluster, child.size);
    }
}

void EverdriveCard::Layout()
{
    // The size of a folder's list does not depend on where things are, so make it once to count and once to fill in.
    m_next_cluster = 2;
    m_order.clear();
    for (u32 i = 0; i < m_nodes.size(); i++)
    {
        Node& node = m_nodes[i];
        u64 bytes = node.size;
        if (node.directory)
        {
            WriteEntries(node);
            bytes = node.data.size() + 32;
        }
        node.clusters = (u32)((bytes + kClusterBytes - 1) / kClusterBytes);
        node.cluster = node.clusters ? m_next_cluster : 0;
        m_next_cluster += node.clusters;
        if (node.clusters)
            m_order.push_back(i);
    }
    for (u32 i = 0; i < m_nodes.size(); i++)
    {
        if (m_nodes[i].directory)
            WriteEntries(m_nodes[i]);
    }
    m_total_clusters = std::max(m_next_cluster + 1024, (u32)118000);
    m_fat_sectors = ((m_total_clusters + 2) * 4 + 511) / 512;
    m_data = kStart + kReserved + 2 * m_fat_sectors;
}

const EverdriveCard::Node* EverdriveCard::NodeAt(u32 cluster) const
{
    size_t low = 0, high = m_order.size();
    while (low < high)
    {
        size_t middle = (low + high) / 2;
        const Node& node = m_nodes[m_order[middle]];
        if (cluster < node.cluster)
            high = middle;
        else if (cluster >= node.cluster + node.clusters)
            low = middle + 1;
        else
            return &node;
    }
    return NULL;
}

void EverdriveCard::CloseFile()
{
    if (m_file)
        fclose(m_file);
    m_file = NULL;
    m_file_node = NULL;
}

bool EverdriveCard::ReadSector(u32 lba, u8* out)
{
    memset(out, 0, 512);
    if (!IsOpen())
        return false;

    std::map<u32, std::vector<u8> >::const_iterator other = m_other.find(lba);
    if (other != m_other.end())
    {
        memcpy(out, &other->second[0], 512);
        return true;
    }

    u32 size = m_data - kStart + m_total_clusters * kPerCluster;
    if (lba == 0)
    {
        out[450] = 0x0C;
        out[447] = out[451] = 0xFE;
        out[448] = out[449] = out[452] = out[453] = 0xFF;
        Put32(out + 454, kStart);
        Put32(out + 458, size);
        Put16(out + 510, 0xAA55);
    }
    else if ((lba == kStart) || (lba == kStart + 6))
    {
        memcpy(out, "\xEB\x58\x90MSDOS5.0", 11);
        Put16(out + 11, 512);
        out[13] = kPerCluster;
        Put16(out + 14, kReserved);
        out[16] = 2;
        out[21] = 0xF8;
        Put16(out + 24, 63);
        Put16(out + 26, 255);
        Put32(out + 28, kStart);
        Put32(out + 32, size);
        Put32(out + 36, m_fat_sectors);
        Put32(out + 44, m_nodes[0].cluster);
        Put16(out + 48, 1);
        Put16(out + 50, 6);
        out[64] = 0x80;
        out[66] = 0x29;
        memcpy(out + 67, "XDPCGGEDXDP    FAT32   ", 23);
        Put16(out + 510, 0xAA55);
    }
    else if ((lba == kStart + 1) || (lba == kStart + 7))
    {
        memcpy(out, "RRaA", 4);
        memcpy(out + 484, "rrAa", 4);
        Put32(out + 488, m_total_clusters + 2 - m_next_cluster);
        Put32(out + 492, m_next_cluster);
        Put16(out + 510, 0xAA55);
    }
    else if ((lba >= kStart + kReserved) && (lba < m_data))
    {
        u32 first = ((lba - kStart - kReserved) % m_fat_sectors) * 128;
        const Node* node = NULL;
        for (u32 i = 0; i < 128; i++)
        {
            u32 cluster = first + i;
            if (cluster < 2)
                Put32(out + i * 4, cluster ? 0x0FFFFFFF : 0x0FFFFFF8);
            else if (cluster < m_next_cluster)
            {
                if (!node || (cluster >= node->cluster + node->clusters))
                    node = NodeAt(cluster);
                if (node)
                    Put32(out + i * 4, (cluster + 1 == node->cluster + node->clusters) ? 0x0FFFFFFF : cluster + 1);
            }
        }
    }
    else if (lba >= m_data)
    {
        const Node* node = NodeAt((lba - m_data) / kPerCluster + 2);
        if (!node)
            return true;
        u32 offset = (lba - m_data - (node->cluster - 2) * kPerCluster) * 512;
        if (node->directory)
        {
            if (offset < node->data.size())
                memcpy(out, &node->data[offset], std::min((size_t)512, node->data.size() - offset));
        }
        else if (offset < node->size)
        {
            if (m_file_node != node)
            {
                CloseFile();
                m_file = fopen_utf8(Long(PathOf(*node)).c_str(), "rb");
                m_file_node = m_file ? node : NULL;
            }
            size_t wanted = std::min((u32)512, node->size - offset);
            if (!m_file || (fseek(m_file, (long)offset, SEEK_SET) != 0) || (fread(out, 1, wanted, m_file) != wanted))
            {
                Error("EverDrive: %s could not be read", PathOf(*node).c_str());
                CloseFile();
                return false;
            }
        }
    }
    return true;
}

bool EverdriveCard::CopyToChanges(Node& node)
{
    std::string from = PathOf(node), to = Join(m_layers[0], node.relative);
    create_directory_if_not_exists(Long(m_layers[0]).c_str());
    for (size_t slash = node.relative.find('/'); slash != std::string::npos; slash = node.relative.find('/', slash + 1))
        create_directory_if_not_exists(Long(Join(m_layers[0], node.relative.substr(0, slash))).c_str());

    std::vector<u8> data(node.size);
    FILE* in = fopen_utf8(Long(from).c_str(), "rb");
    bool good = in && (fread(&data[0], 1, data.size(), in) == data.size());
    if (in)
        fclose(in);
    if (!good)
        return false;
    std::string temporary = to + ".new";
    FILE* out = fopen_utf8(Long(temporary).c_str(), "wb");
    good = out && (fwrite(&data[0], 1, data.size(), out) == data.size());
    if (out && (fclose(out) != 0))
        good = false;
    if (!good || !rename_file_utf8(Long(temporary).c_str(), Long(to).c_str()))
        return false;
    node.layer = 0;
    return true;
}

bool EverdriveCard::WriteSector(u32 lba, const u8* in)
{
    if (!IsOpen())
        return false;
    const Node* found = (lba >= m_data) ? NodeAt((lba - m_data) / kPerCluster + 2) : NULL;
    if (!found || found->directory)
    {
        // The menu only rewrites files that exist, so this is not expected.
        Log("EverDrive: write outside a file, sector %u", lba);
        m_other[lba].assign(in, in + 512);
        return true;
    }

    Node& node = m_nodes[found - &m_nodes[0]];
    u32 offset = (lba - m_data - (node.cluster - 2) * kPerCluster) * 512;
    if (offset >= node.size)
        return true;
    CloseFile();
    if ((node.layer != 0) && !CopyToChanges(node))
    {
        Error("EverDrive: %s could not be copied to the changes folder", node.relative.c_str());
        return false;
    }
    size_t wanted = std::min((u32)512, node.size - offset);
    FILE* file = fopen_utf8(Long(PathOf(node)).c_str(), "r+b");
    bool good = file && (fseek(file, (long)offset, SEEK_SET) == 0) && (fwrite(in, 1, wanted, file) == wanted);
    if (file && (fclose(file) != 0))
        good = false;
    if (!good)
        Error("EverDrive: %s could not be written", PathOf(node).c_str());
    return good;
}

// ---------------------------------------------------------------- the card's SPI side (SDHC, addresses in sectors)

void EverdriveCard::ResetBus()
{
    m_out.clear();
    m_command.clear();
    m_write.clear();
    m_application_command = false;
    m_writing = false;
    m_receiving = false;
    m_multiple = false;
    m_multiple_lba = 0;
    m_write_lba = 0;
}

void EverdriveCard::QueueBlock(u32 lba)
{
    u8 data[512];
    if (!ReadSector(lba, data))
    {
        m_out.push_back(0x08);                  // error token: out of range
        m_multiple = false;
        return;
    }
    m_out.push_back(0xFE);
    m_out.insert(m_out.end(), data, data + 512);
    m_out.push_back(0xAA);                      // CRC, which the menu does not check
    m_out.push_back(0xAA);
}

u8 EverdriveCard::Exchange(u8 value)
{
    if (!IsOpen())
        return 0xFF;
    if (m_out.empty() && m_multiple && (value == 0xFF))
        QueueBlock(++m_multiple_lba);
    u8 answer = 0xFF;
    if (!m_out.empty())
    {
        answer = m_out.front();
        m_out.pop_front();
    }

    if (m_receiving)
    {
        m_write.push_back(value);
        if (m_write.size() == 514)
        {
            bool good = WriteSector(m_write_lba, &m_write[0]);
            m_receiving = m_writing = false;
            m_out.push_back(good ? 0x05 : 0x0D);
            m_out.push_back(0x00);
            m_out.push_back(0x00);
            m_out.push_back(0xFF);
        }
    }
    else if (m_writing)
    {
        if (value == 0xFE)
        {
            m_write.clear();
            m_receiving = true;
        }
    }
    else if (m_command.empty())
    {
        if ((value & 0xC0) == 0x40)
            m_command.push_back(value);
    }
    else
    {
        m_command.push_back(value);
        if (m_command.size() == 6)
        {
            u8 command = m_command[0] & 0x3F;
            u32 argument = ((u32)m_command[1] << 24) | ((u32)m_command[2] << 16) | ((u32)m_command[3] << 8) | m_command[4];
            m_command.clear();
            Command(command, argument);
        }
    }
    return answer;
}

void EverdriveCard::Command(u8 command, u32 argument)
{
    static const u8 cmd8[] = { 0x01, 0x00, 0x00, 0x01, 0xAA };
    static const u8 cmd58[] = { 0x00, 0xC0, 0xFF, 0x80, 0x00 };
    bool application = m_application_command;
    m_application_command = false;
    m_multiple = false;
    m_out.clear();
    m_out.push_back(0xFF);

    switch (command)
    {
        case 0:
            m_out.push_back(0x01);
            break;
        case 8:
            m_out.insert(m_out.end(), cmd8, cmd8 + 5);
            break;
        case 12:
            m_out.push_back(0x00);
            m_out.push_back(0x00);
            break;
        case 17:
        case 18:
            m_out.push_back(0x00);
            m_out.push_back(0xFF);
            m_multiple = (command == 18);
            m_multiple_lba = argument;
            QueueBlock(argument);
            break;
        case 24:
            m_out.push_back(0x00);
            m_writing = true;
            m_write_lba = argument;
            break;
        case 41:
            m_out.push_back(application ? 0x00 : 0x04);
            break;
        case 55:
            m_out.push_back(0x01);
            m_application_command = true;
            break;
        case 58:
            m_out.insert(m_out.end(), cmd58, cmd58 + 5);
            break;
        default:
            m_out.push_back(0x04);
            Log("EverDrive: SD command %d is not emulated", command);
    }
}
