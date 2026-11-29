// SPDX-License-Identifier: LGPL-2.1-or-later

#ifndef APP_GEOMETRYCACHE_H
#define APP_GEOMETRYCACHE_H

#include <string>
#include <vector>

#include <FCConfig.h>

namespace App
{

class Document;
class DocumentObject;
class Property;

/**
 * Content-addressed cache for shape geometry (Phase 4 of the git-friendly
 * file format work, see GitFriendly-Phase4-CacheOut-Design.md).
 *
 * A cache entry holds one shape property's (.brp/.bin + .Map.txt) pair,
 * keyed by a fingerprint over the shape's recompute closure. Validity
 * lives in the key, not in the directory: an entry is only ever returned
 * for its exact fingerprint, so there is no stale-hit path — only misses
 * (which cost a recompute, never a wrong shape).
 *
 * Layering: this class lives in App. It works on the document object
 * graph and canonical property serialization only. It never includes a
 * Mod or Gui header and adds no dependency in either direction.
 */
class AppExport GeometryCache
{
public:
    /// Cache format version, part of every fingerprint. Bump on any
    /// fingerprint-definition change; old entries then simply miss.
    static const char* cacheFormatVersion();

    /// Cache root for a document: the per-document CacheDir override
    /// when set, else <getUserCachePath()>/freecad-geom.
    /// Returns an empty string when no usable root exists.
    static std::string cacheRoot(App::Document* doc);

    /// True when the fingerprint is a 64-char lowercase hex string,
    /// i.e. a real SHA-256 digest. Anything else is rejected so a
    /// hostile or corrupt cache= value can never escape the cache root
    /// through entryDir() ("../" traversal) or collide by accident.
    static bool isValidFingerprint(const std::string& fingerprint);

    /// Directory holding one entry: <root>/<fp[0:2]>/<fp>
    static std::string entryDir(const std::string& root, const std::string& fingerprint);

    /// Entry file names inside entryDir().
    static std::string brpFileName(bool binary);
    static const char* mapFileName();

    /// True when both entry files exist and the .brp is non-empty.
    /// (The .Map.txt may legitimately be 0 bytes for a map-less shape.)
    static bool entryExists(
        const std::string& root,
        const std::string& fingerprint,
        bool binary
    );

    /// Atomically store an entry (temp files + rename). Creates parent
    /// directories with owner-only permissions. Never throws.
    /// Returns false on any IO failure; the caller must fall back to
    /// an in-file BRep.
    static bool storeEntry(
        const std::string& root,
        const std::string& fingerprint,
        bool binary,
        const std::string& brpBytes,
        const std::string& mapBytes
    );

    /// Load an entry's bytes. Returns false when the entry is missing
    /// or unreadable; a truncated/corrupt entry must be treated as a
    /// miss by the caller, never as a shape.
    static bool loadEntry(
        const std::string& root,
        const std::string& fingerprint,
        bool binary,
        std::string& brpBytes,
        std::string& mapBytes
    );

    /// Delete an entry (both files, plus the directory when empty).
    /// Used for corrupt entries so they cannot poison later loads.
    static void removeEntry(const std::string& root, const std::string& fingerprint);

    /// LRU eviction: delete oldest entries (by mtime) until the cache
    /// is at most maxBytes. Best-effort, never throws.
    static void prune(const std::string& root, long long maxBytes);

    /// Default size cap in bytes, from the GeometryCacheSizeMB user
    /// parameter (default 2048 MB).
    static long long defaultMaxBytes();

    /// Structural eligibility (design §5): the owner type is on the
    /// v1 whitelist (Part::Feature, PartDesign::Feature) and the
    /// recompute closure contains no XLink, no link to another
    /// document, and no file-backed property. Sketches are excluded
    /// by design deviation D-1 (see GeometryCache.cpp).
    /// Does NOT check the shape itself (empty shapes) or the document
    /// opt-in — the caller checks those.
    static bool isEligible(App::DocumentObject* owner);

    /// Fingerprint for a shape property (design §3.1):
    ///   SHA-256("FCGEOM1" | FreeCAD version + build revision
    ///           | OCCT version | closure, in topological order:
    ///             TypeId | canonical property serialization
    ///             | element-map versions | property tag)
    /// Returns an empty string when the fingerprint cannot be computed
    /// (cyclic closure, unresolvable addon version, ...). An empty
    /// fingerprint means "not cacheable", never "cache under an empty key".
    static std::string computeFingerprint(App::DocumentObject* owner, const char* propertyTag);

    /// Hex SHA-256 of a byte string.
    static std::string sha256Hex(const std::string& data);

    /// Canonical serialization of one object's properties (design §3.1):
    /// every non-transient, persistable property, sorted by name, as
    /// name + type + Property::Save output at full (16-digit) float
    /// precision, with shape-carrying properties excluded (their
    /// element-map version is recorded separately by
    /// computeFingerprint) and Python proxy values replaced by their
    /// module + class (the proxy dict is not hashed — addon code is
    /// covered by the version salt instead).
    /// Returns false on failure (caller: treat the fingerprint as
    /// uncomputable). Exposed for the unit test; computeFingerprint is
    /// the real entry point.
    static bool serializeObjectProperties(App::DocumentObject* obj, std::string& out);

private:
    // Salt for one addon-owned proxy in the closure:
    // "module|class|version-or-file-mtime". Returns false when a proxy
    // exists but its version cannot be determined (then the fingerprint
    // is uncomputable); true with an empty salt when there is no proxy.
    static bool addonSalt(App::DocumentObject* obj, std::string& salt);
};

}  // namespace App

#endif  // APP_GEOMETRYCACHE_H
