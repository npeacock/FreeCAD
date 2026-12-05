// SPDX-License-Identifier: LGPL-2.1-or-later

#include "PreCompiled.h"

#include "GeometryCache.h"

#include <algorithm>
#include <atomic>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <limits>
#include <map>
#include <set>

#include <QCryptographicHash>

#include <Base/Console.h>
#include <Base/Interpreter.h>
#include <Base/TimeInfo.h>
#include <Base/Writer.h>
#include <CXX/Objects.hxx>

#include "Application.h"
#include "Document.h"
#include "DocumentObject.h"
#include "Property.h"
#include "PropertyFile.h"
#include "PropertyGeo.h"
#include "PropertyLinks.h"
#include "PropertyPythonObject.h"

namespace fs = std::filesystem;

namespace App
{

namespace
{

// Properties that are identity or display only: they never change a
// shape, so they must not change the fingerprint. (Visibility and
// Label are DocumentObject properties; the UUIDs identify the object
// in its document, not its geometry.)
bool isExcludedByName(const std::string& name)
{
    return name == "Visibility" || name == "Label" || name == "_ObjectUUID"
        || name == "_SourceUUID";
}

// Module + class of a Python proxy object. A null proxy (no addon code
// attached) yields empty module/class and true — it contributes nothing.
// Returns false only when a non-null proxy cannot be introspected; the
// caller must then treat the fingerprint as uncomputable, never guess.
bool proxyModuleClass(App::PropertyPythonObject* proxy, std::string& module, std::string& cls)
{
    module.clear();
    cls.clear();
    Base::PyGILStateLocker lock;
    try {
        Py::Object obj = proxy->getValue();
        if (obj.isNull() || obj.ptr() == Py_None) {
            // No proxy attached (unset, or explicitly None): no addon code.
            return true;
        }
        Py::Object kls = obj.getAttr("__class__");
        Py::String mod(kls.getAttr("__module__"));
        Py::String name(kls.getAttr("__name__"));
        module = static_cast<std::string>(mod);
        cls = static_cast<std::string>(name);
        return !module.empty() && !cls.empty();
    }
    catch (Py::Exception&) {
        PyErr_Clear();
        return false;
    }
}

bool readWholeFile(const std::string& path, std::string& out)
{
    std::ifstream in(path, std::ios::binary);
    if (!in) {
        return false;
    }
    out.assign(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
    return !in.bad();
}

bool writeWholeFileAtomic(const std::string& finalPath, const std::string& bytes)
{
    static std::atomic<unsigned long> counter {0};
    auto stamp = std::chrono::steady_clock::now().time_since_epoch().count();
    std::string tmp = finalPath + ".tmp-" + std::to_string(stamp) + "-"
        + std::to_string(counter.fetch_add(1));
    {
        std::ofstream out(tmp, std::ios::binary | std::ios::trunc);
        if (!out) {
            return false;
        }
        out.write(bytes.data(), static_cast<std::streamsize>(bytes.size()));
        out.flush();
        if (!out) {
            std::error_code ec;
            fs::remove(tmp, ec);
            return false;
        }
    }
    std::error_code ec;
    fs::rename(tmp, finalPath, ec);
    if (ec) {
        // Windows rename does not replace an existing file: remove and retry.
        // A reader racing us sees a missing file, which is a miss, never a
        // partial entry — safe by design.
        std::error_code ec2;
        fs::remove(finalPath, ec2);
        ec.clear();
        fs::rename(tmp, finalPath, ec);
        if (ec) {
            std::error_code ec3;
            fs::remove(tmp, ec3);
            return false;
        }
    }
    std::error_code ec4;
    fs::permissions(
        finalPath,
        fs::perms::owner_read | fs::perms::owner_write,
        fs::perm_options::replace,
        ec4
    );
    return true;
}

void makeOwnerOnlyDir(const std::string& dir)
{
    std::error_code ec;
    fs::create_directories(dir, ec);
    if (ec) {
        return;
    }
    // Best effort: shapes can be proprietary, so the cache must not be
    // world-readable. A failure here is not fatal (umask still applies).
    std::error_code ec2;
    fs::permissions(dir, fs::perms::owner_all, fs::perm_options::replace, ec2);
}

}  // namespace

const char* GeometryCache::cacheFormatVersion()
{
    return "FCGEOM1";
}

const char* GeometryCache::mapFileName()
{
    return "Shape.Map.txt";
}

std::string GeometryCache::brpFileName(bool binary)
{
    return binary ? "Shape.bin" : "Shape.brp";
}

std::string GeometryCache::cacheRoot(App::Document* doc)
{
    if (doc) {
        std::string override = doc->CacheDir.getValue();
        if (!override.empty()) {
            return override;
        }
    }
    std::string root = App::Application::getUserCachePath();
    if (root.empty()) {
        return {};
    }
    return root + "freecad-geom";
}

bool GeometryCache::isValidFingerprint(const std::string& fingerprint)
{
    if (fingerprint.size() != 64) {
        return false;
    }
    for (char c : fingerprint) {
        if (!((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f'))) {
            return false;
        }
    }
    return true;
}

std::string GeometryCache::entryDir(const std::string& root, const std::string& fingerprint)
{
    if (root.empty() || !isValidFingerprint(fingerprint)) {
        return {};
    }
    return root + "/" + fingerprint.substr(0, 2) + "/" + fingerprint;
}

bool GeometryCache::entryExists(
    const std::string& root,
    const std::string& fingerprint,
    bool binary
)
{
    std::string dir = entryDir(root, fingerprint);
    if (dir.empty()) {
        return false;
    }
    std::error_code ec;
    auto brpSize = fs::file_size(dir + "/" + brpFileName(binary), ec);
    if (ec || brpSize == 0) {
        return false;
    }
    std::error_code ec2;
    return fs::exists(dir + "/" + mapFileName(), ec2) && !ec2;
}

bool GeometryCache::storeEntry(
    const std::string& root,
    const std::string& fingerprint,
    bool binary,
    const std::string& brpBytes,
    const std::string& mapBytes
)
{
    if (fingerprint.empty() || brpBytes.empty()) {
        return false;
    }
    std::string dir = entryDir(root, fingerprint);
    if (dir.empty()) {
        return false;
    }
    makeOwnerOnlyDir(dir);
    std::error_code ec;
    if (!fs::is_directory(dir, ec)) {
        return false;
    }
    if (!writeWholeFileAtomic(dir + "/" + brpFileName(binary), brpBytes)) {
        return false;
    }
    if (!writeWholeFileAtomic(dir + "/" + mapFileName(), mapBytes)) {
        return false;
    }
    prune(root, defaultMaxBytes());
    return true;
}

bool GeometryCache::loadEntry(
    const std::string& root,
    const std::string& fingerprint,
    bool binary,
    std::string& brpBytes,
    std::string& mapBytes
)
{
    std::string dir = entryDir(root, fingerprint);
    if (dir.empty()) {
        return false;
    }
    if (!readWholeFile(dir + "/" + brpFileName(binary), brpBytes) || brpBytes.empty()) {
        return false;
    }
    // The map file may legitimately be 0 bytes (map-less shape).
    if (!readWholeFile(dir + "/" + mapFileName(), mapBytes)) {
        return false;
    }
    return true;
}

void GeometryCache::removeEntry(const std::string& root, const std::string& fingerprint)
{
    std::string dir = entryDir(root, fingerprint);
    if (dir.empty()) {
        return;
    }
    std::error_code ec;
    fs::remove(dir + "/" + brpFileName(false), ec);
    fs::remove(dir + "/" + brpFileName(true), ec);
    fs::remove(dir + "/" + mapFileName(), ec);
    // Remove the directory when empty (and its parent shard when empty).
    fs::remove(dir, ec);
    fs::remove(fs::path(dir).parent_path(), ec);
}

void GeometryCache::prune(const std::string& root, long long maxBytes)
{
    if (root.empty() || maxBytes < 0) {
        return;
    }
    // Group files by entry directory: an entry is evicted whole, never
    // split into a live .brp with a dead .Map.txt (or vice versa).
    struct Entry
    {
        fs::path dir;
        uintmax_t size = 0;
        fs::file_time_type mtime {};
        bool haveMtime = false;
    };
    std::map<fs::path, Entry> byDir;
    uintmax_t total = 0;
    std::error_code ec;
    for (auto it = fs::recursive_directory_iterator(root, ec);
         it != fs::recursive_directory_iterator();
         it.increment(ec)) {
        if (ec) {
            break;
        }
        if (!it->is_regular_file(ec) || ec) {
            continue;
        }
        // Only entry files (root/<shard>/<fp>/<file>) are grouped;
        // anything else under the root is left alone.
        auto rel = it->path().lexically_relative(root);
        if (std::distance(rel.begin(), rel.end()) != 3) {
            continue;
        }
        auto sz = it->file_size(ec);
        if (ec) {
            continue;
        }
        auto mt = it->last_write_time(ec);
        if (ec) {
            continue;
        }
        auto& e = byDir[it->path().parent_path()];
        e.dir = it->path().parent_path();
        e.size += sz;
        if (!e.haveMtime || mt > e.mtime) {
            e.mtime = mt;
            e.haveMtime = true;
        }
        total += sz;
    }
    if (total <= static_cast<uintmax_t>(maxBytes)) {
        return;
    }
    std::vector<Entry> entries;
    for (auto& [dir, e] : byDir) {
        (void)dir;
        entries.push_back(e);
    }
    std::sort(entries.begin(), entries.end(), [](const Entry& a, const Entry& b) {
        return a.mtime < b.mtime;
    });
    for (const auto& e : entries) {
        if (total <= static_cast<uintmax_t>(maxBytes)) {
            break;
        }
        std::error_code ec2;
        auto removed = fs::remove_all(e.dir, ec2);
        if (!ec2 && removed > 0) {
            total -= std::min<uintmax_t>(e.size, total);
        }
    }
}

long long GeometryCache::defaultMaxBytes()
{
    long long mb = 2048;
    try {
        mb = App::GetApplication()
                 .GetParameterGroupByPath("User parameter:BaseApp/Preferences/Document")
                 ->GetInt("GeometryCacheSizeMB", 2048);
    }
    catch (...) {
        mb = 2048;
    }
    if (mb < 0) {
        mb = 0;
    }
    return mb * 1024LL * 1024LL;
}

std::string GeometryCache::sha256Hex(const std::string& data)
{
    QCryptographicHash hash(QCryptographicHash::Sha256);
    hash.addData(QByteArray(data.data(), static_cast<int>(data.size())));
    return hash.result().toHex().toStdString();
}

bool GeometryCache::serializeObjectProperties(App::DocumentObject* obj, std::string& out)
{
    out.clear();
    if (!obj) {
        return false;
    }
    std::map<std::string, App::Property*> props;
    obj->getPropertyMap(props);
    // Same float precision as the file writer (Writer.cpp sets
    // digits10+1 on the zip stream); a StringWriter defaults to 6,
    // which would make the fingerprint blind to small changes.
    Base::StringWriter writer;
    writer.Stream().precision(std::numeric_limits<double>::digits10 + 1);
    for (const auto& [name, prop] : props) {
        if (!prop) {
            continue;
        }
        if (prop->testStatus(App::Property::PropNoPersist)) {
            continue;
        }
        if (prop->testStatus(App::Property::Transient)
            || (prop->getType() & Prop_Transient)) {
            continue;
        }
        if (isExcludedByName(name)) {
            continue;
        }
        // Shape-carrying properties: the value is the cached payload
        // itself, so it must not be part of its own key. Their
        // element-map version is recorded by computeFingerprint.
        if (prop->getTypeId().isDerivedFrom(App::PropertyComplexGeoData::getClassTypeId())) {
            continue;
        }
        writer.Stream() << "<Property name=\"" << name << "\" type=\""
                        << prop->getTypeId().getName() << "\">\n";
        if (auto* proxy = freecad_cast<App::PropertyPythonObject*>(prop)) {
            // The proxy dict is not hashed: it can hold cached/computed
            // state, and its serialization is not a stable function of
            // the shape inputs. Module + class identify the code; the
            // addon version salt (addonSalt) identifies which version.
            std::string module;
            std::string cls;
            if (!proxyModuleClass(proxy, module, cls)) {
                return false;
            }
            writer.Stream() << "<Python module=\"" << module << "\" class=\"" << cls
                            << "\"/>\n";
        }
        else {
            try {
                prop->Save(writer);
            }
            catch (...) {
                return false;
            }
        }
        writer.Stream() << "</Property>\n";
    }
    out = writer.getString();
    return true;
}

bool GeometryCache::addonSalt(App::DocumentObject* obj, std::string& salt)
{
    salt.clear();
    if (!obj) {
        return false;
    }
    auto* proxy = freecad_cast<App::PropertyPythonObject*>(obj->getPropertyByName("Proxy"));
    if (!proxy) {
        return true;  // no addon proxy: nothing to salt
    }
    std::string module;
    std::string cls;
    if (!proxyModuleClass(proxy, module, cls)) {
        return false;
    }
    if (module.empty()) {
        return true;  // no addon code attached: nothing to salt
    }
    if (module == "__main__") {
        // A macro-defined proxy has no file and no version: its code can
        // change without any fingerprint input changing. Ineligible.
        return false;
    }
    Base::PyGILStateLocker lock;
    try {
        Py::Module sys(PyImport_ImportModule("sys"), true);
        if (sys.isNull()) {
            return false;
        }
        // sys.modules is a plain dict; Py::Object has no subscript, so
        // use the C API (borrowed reference — sys.modules lives forever).
        PyObject* modulesDict = PyObject_GetAttrString(sys.ptr(), "modules");
        if (!modulesDict) {
            PyErr_Clear();
            return false;
        }
        PyObject* modBorrowed = PyDict_GetItemString(modulesDict, module.c_str());
        Py_DECREF(modulesDict);
        if (!modBorrowed) {
            PyErr_Clear();
            return false;
        }
        Py::Object modObj(modBorrowed, false);
        std::string version;
        if (modObj.hasAttr("__version__")) {
            Py::Object v = modObj.getAttr("__version__");
            Py::Object s(PyObject_Str(v.ptr()), true);
            if (!s.isNull()) {
                version = static_cast<std::string>(Py::String(s));
            }
        }
        if (version.empty()) {
            // No declared version: fall back to the module file mtime.
            // Coarse but safe — it over-invalidates, never under-invalidates.
            if (!modObj.hasAttr("__file__")) {
                return false;
            }
            std::string file = static_cast<std::string>(Py::String(modObj.getAttr("__file__")));
            Base::FileInfo fi(file);
            if (!fi.exists()) {
                return false;
            }
            auto secs = std::chrono::duration_cast<std::chrono::seconds>(
                            fi.lastModified().time_since_epoch()
            )
                            .count();
            version = "mtime:" + std::to_string(secs);
        }
        salt = module + "|" + cls + "|" + version;
        return !salt.empty();
    }
    catch (Py::Exception&) {
        PyErr_Clear();
        return false;
    }
}

bool GeometryCache::isEligible(App::DocumentObject* owner)
{
    if (!owner) {
        return false;
    }
    App::Document* doc = owner->getDocument();
    if (!doc) {
        return false;
    }
    // v1 whitelist (design §5). Type lookup by name keeps App free of a
    // link dependency on the workbench modules: when a module is not
    // loaded its types are not registered and no such live object exists.
    static const char* whitelist[] = {
        "Part::Feature",
        "PartDesign::Feature",
        // Sketches are deliberately NOT on the whitelist (design deviation
        // D-1): a sketch that loads with a null shape triggers
        // SketchObject::onSketchRestore() to solve-and-set the shape, and
        // the sketch's Placement is reset to the origin during restore.
        // Downstream features then silently compute wrong geometry that no
        // recompute repairs (bracket Pocket, gate 8/D5 evidence). Sketch
        // shapes are wires and small; the solids carry the file-size win.
        // Sketches remain fingerprint dependencies through the closure.
    };
    bool whitelisted = false;
    for (const char* typeName : whitelist) {
        Base::Type ty = Base::Type::fromName(typeName);
        if (!ty.isBad() && owner->isDerivedFrom(ty)) {
            whitelisted = true;
            break;
        }
    }
    if (!whitelisted) {
        return false;
    }
    // Exclusion (design deviation D-1): Sketcher::SketchObject
    // derives from Part::Feature, so it passes the whitelist
    // above -- explicitly reject it. A sketch that loads with a
    // null shape triggers SketchObject::onSketchRestore() to
    // solve-and-set the shape, and the sketch Placement is reset
    // to the origin during restore; downstream features then
    // silently compute wrong geometry that no recompute repairs.
    {
        Base::Type skTy = Base::Type::fromName("Sketcher::SketchObject");
        if (!skTy.isBad() && owner->isDerivedFrom(skTy)) {
            return false;
        }
    }
    // Recompute closure: no XLink, no link to another document, no
    // file-backed property (an imported STEP file's BRep IS the data —
    // there is nothing to recompute from). PropertyFileIncluded derives
    // from PropertyFile and is excluded by the same check.
    std::vector<App::DocumentObject*> closure;
    try {
        closure.push_back(owner);
        for (auto* o : owner->getOutListRecursive()) {
            closure.push_back(o);
        }
    }
    catch (const Base::Exception&) {
        return false;  // cyclic closure: not cacheable
    }
    for (auto* o : closure) {
        if (!o || o->getDocument() != doc) {
            return false;
        }
        std::vector<App::Property*> props;
        o->getPropertyList(props);
        for (auto* p : props) {
            if (!p) {
                continue;
            }
            if (p->getTypeId().isDerivedFrom(App::PropertyXLink::getClassTypeId())) {
                return false;
            }
            if (p->getTypeId().isDerivedFrom(App::PropertyFile::getClassTypeId())) {
                return false;
            }
        }
    }
    return true;
}

std::string GeometryCache::computeFingerprint(App::DocumentObject* owner, const char* propertyTag)
{
    if (!owner || !propertyTag) {
        return {};
    }
    App::Document* doc = owner->getDocument();
    if (!doc) {
        return {};
    }
    // Recompute closure, in the document's topological order (the same
    // order recompute uses, so "everything recompute would read" is by
    // construction "everything the fingerprint covers" for in-document
    // inputs).
    std::set<App::DocumentObject*> closureSet;
    try {
        closureSet.insert(owner);
        for (auto* o : owner->getOutListRecursive()) {
            closureSet.insert(o);
        }
    }
    catch (const Base::Exception&) {
        return {};
    }
    std::vector<App::DocumentObject*> ordered;
    try {
        for (auto* o : doc->topologicalSort()) {
            if (closureSet.count(o)) {
                ordered.push_back(o);
            }
        }
    }
    catch (...) {
        return {};
    }
    if (ordered.size() != closureSet.size()) {
        return {};
    }

    std::string canon;
    canon += cacheFormatVersion();
    canon += "\n";
    const auto& cfg = App::Application::Config();
    auto cfgValue = [&cfg](const char* key) {
        auto it = cfg.find(key);
        return it == cfg.end() ? std::string("unknown") : it->second;
    };
    canon += cfgValue("ExeVersion");
    canon += "\n";
    canon += cfgValue("BuildRevision");
    canon += "\n";
    canon += cfgValue("OCC_VERSION");
    canon += "\n";

    for (auto* o : ordered) {
        canon += o->getTypeId().getName();
        canon += "\n";
        std::string props;
        if (!serializeObjectProperties(o, props)) {
            return {};
        }
        canon += props;
        // Element-map versions of every shape property in the closure:
        // a map-version change (e.g. sm1 -> sm2) must miss, not hit.
        std::vector<App::Property*> objProps;
        o->getPropertyList(objProps);
        for (auto* p : objProps) {
            if (p
                && p->getTypeId().isDerivedFrom(
                    App::PropertyComplexGeoData::getClassTypeId()
                )) {
                canon += "MapVersion:";
                canon += p->getName();
                canon += "=";
                canon += o->getElementMapVersion(p);
                canon += "\n";
            }
        }
        std::string salt;
        if (!addonSalt(o, salt)) {
            return {};
        }
        if (!salt.empty()) {
            canon += "Addon:";
            canon += salt;
            canon += "\n";
        }
    }
    canon += "Tag:";
    canon += propertyTag;
    canon += "\n";
    return sha256Hex(canon);
}

}  // namespace App
