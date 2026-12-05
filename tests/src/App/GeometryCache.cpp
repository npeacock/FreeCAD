// SPDX-License-Identifier: LGPL-2.1-or-later

#include <gtest/gtest.h>
#include <gmock/gmock.h>

#include <filesystem>
#include <fstream>

#include "App/Application.h"
#include "App/Document.h"
#include "App/DocumentObject.h"
#include "App/GeometryCache.h"
#include "App/PropertyLinks.h"
#include "App/PropertyStandard.h"
#include <src/App/InitApplication.h>

namespace fs = std::filesystem;

using ::testing::Eq;
using ::testing::Ne;

// NOLINTBEGIN(readability-magic-numbers)

class GeometryCacheTest: public ::testing::Test
{
protected:
    static void SetUpTestSuite()
    {
        tests::initApplication();
    }

    void SetUp() override
    {
        _docName = App::GetApplication().getUniqueDocumentName("geocache");
        _doc = App::GetApplication().newDocument(_docName.c_str(), "testUser");
        _obj = _doc->addObject("App::FeaturePython", "TestObj");
        ASSERT_TRUE(_obj != nullptr);
        // Dynamic properties to fingerprint: a float, a string, a link.
        _obj->addDynamicProperty("App::PropertyFloat", "TestFloat");
        _obj->addDynamicProperty("App::PropertyString", "TestString");
        _obj->addDynamicProperty("App::PropertyLink", "TestLink");
        _other = _doc->addObject("App::FeaturePython", "OtherObj");
        ASSERT_TRUE(_other != nullptr);
        _root = fs::temp_directory_path() / ("geocache-test-" + _docName);
        fs::remove_all(_root);
    }

    void TearDown() override
    {
        App::GetApplication().closeDocument(_docName.c_str());
        std::error_code ec;
        fs::remove_all(_root, ec);
    }

    App::DocumentObject* obj()
    {
        return _obj;
    }

    void setFloat(double v)
    {
        auto* prop = freecad_cast<App::PropertyFloat*>(_obj->getPropertyByName("TestFloat"));
        ASSERT_TRUE(prop != nullptr);
        prop->setValue(v);
    }

    App::Document* _doc {nullptr};
    App::DocumentObject* _obj {nullptr};
    App::DocumentObject* _other {nullptr};
    std::string _docName;
    fs::path _root;
};

TEST_F(GeometryCacheTest, sha256KnownVectors)
{
    EXPECT_THAT(
        App::GeometryCache::sha256Hex(""),
        Eq("e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855")
    );
    EXPECT_THAT(
        App::GeometryCache::sha256Hex("abc"),
        Eq("ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
    );
    EXPECT_THAT(App::GeometryCache::sha256Hex("abc").size(), Eq(64U));
}

TEST_F(GeometryCacheTest, fingerprintStableAcrossCalls)
{
    setFloat(10.0);
    std::string fp1 = App::GeometryCache::computeFingerprint(obj(), "Shape");
    std::string fp2 = App::GeometryCache::computeFingerprint(obj(), "Shape");
    EXPECT_FALSE(fp1.empty());
    EXPECT_THAT(fp1, Eq(fp2));
}

TEST_F(GeometryCacheTest, fingerprintChangesOnValueMutation)
{
    setFloat(10.0);
    std::string before = App::GeometryCache::computeFingerprint(obj(), "Shape");
    setFloat(11.0);
    std::string after = App::GeometryCache::computeFingerprint(obj(), "Shape");
    EXPECT_FALSE(before.empty());
    EXPECT_FALSE(after.empty());
    EXPECT_THAT(after, Ne(before));
}

TEST_F(GeometryCacheTest, fingerprintIgnoresDisplayProperties)
{
    setFloat(10.0);
    std::string before = App::GeometryCache::computeFingerprint(obj(), "Shape");
    obj()->Visibility.setValue(false);
    obj()->Label.setValue("Renamed");
    std::string after = App::GeometryCache::computeFingerprint(obj(), "Shape");
    EXPECT_THAT(after, Eq(before));
}

TEST_F(GeometryCacheTest, fingerprintChangesOnLinkRetarget)
{
    auto* link = freecad_cast<App::PropertyLink*>(obj()->getPropertyByName("TestLink"));
    ASSERT_TRUE(link != nullptr);
    link->setValue(_other);
    std::string linked = App::GeometryCache::computeFingerprint(obj(), "Shape");
    link->setValue(nullptr);
    std::string unlinked = App::GeometryCache::computeFingerprint(obj(), "Shape");
    EXPECT_FALSE(linked.empty());
    EXPECT_FALSE(unlinked.empty());
    EXPECT_THAT(linked, Ne(unlinked));
}

TEST_F(GeometryCacheTest, fingerprintTagDistinguishesEntries)
{
    setFloat(10.0);
    std::string shape = App::GeometryCache::computeFingerprint(obj(), "Shape");
    std::string addSub = App::GeometryCache::computeFingerprint(obj(), "AddSubShape");
    EXPECT_FALSE(shape.empty());
    EXPECT_FALSE(addSub.empty());
    EXPECT_THAT(shape, Ne(addSub));
}

TEST_F(GeometryCacheTest, serializationKeepsFullFloatPrecision)
{
    setFloat(1.23456789012345);
    std::string out;
    ASSERT_TRUE(App::GeometryCache::serializeObjectProperties(obj(), out));
    // 16 significant digits: the value must survive verbatim.
    EXPECT_NE(out.find("1.23456789012345"), std::string::npos);
}

TEST_F(GeometryCacheTest, nonWhitelistedTypeIsIneligible)
{
    // App::FeaturePython is not Part::Feature / PartDesign::Feature /
    // Sketcher::SketchObject, so it is never cache-eligible.
    EXPECT_FALSE(App::GeometryCache::isEligible(obj()));
}

TEST_F(GeometryCacheTest, storeLoadRoundTrip)
{
    const std::string fp = App::GeometryCache::sha256Hex("test-entry");
    const std::string brp = "CASCADE Topology V1.0\nfake-brep-bytes";
    const std::string map = "BeginElementMap v1\nfake-map-bytes";
    ASSERT_TRUE(
        App::GeometryCache::storeEntry(_root.string(), fp, false, brp, map)
    );
    EXPECT_TRUE(App::GeometryCache::entryExists(_root.string(), fp, false));
    EXPECT_FALSE(App::GeometryCache::entryExists(_root.string(), fp, true));
    std::string brpOut;
    std::string mapOut;
    ASSERT_TRUE(
        App::GeometryCache::loadEntry(_root.string(), fp, false, brpOut, mapOut)
    );
    EXPECT_THAT(brpOut, Eq(brp));
    EXPECT_THAT(mapOut, Eq(map));
}

TEST_F(GeometryCacheTest, fingerprintValidation)
{
    const std::string good = App::GeometryCache::sha256Hex("ok");
    EXPECT_TRUE(App::GeometryCache::isValidFingerprint(good));
    EXPECT_FALSE(App::GeometryCache::isValidFingerprint(""));
    EXPECT_FALSE(App::GeometryCache::isValidFingerprint("abc"));
    EXPECT_FALSE(App::GeometryCache::isValidFingerprint(std::string(64, 'g')));
    EXPECT_FALSE(App::GeometryCache::isValidFingerprint(std::string(64, 'A')));
    EXPECT_FALSE(App::GeometryCache::isValidFingerprint("../../etc/passwd"));
    EXPECT_FALSE(App::GeometryCache::isValidFingerprint(good + "0"));
    // entryDir refuses anything that is not a real fingerprint.
    EXPECT_TRUE(App::GeometryCache::entryDir(_root.string(), good).empty() == false);
    EXPECT_TRUE(App::GeometryCache::entryDir(_root.string(), "../../x").empty());
    EXPECT_TRUE(App::GeometryCache::entryDir(_root.string(), "").empty());
    // ... and a bad fingerprint can never store or load.
    EXPECT_FALSE(
        App::GeometryCache::storeEntry(_root.string(), "../../x", false, "b", "m")
    );
    std::string brpOut;
    std::string mapOut;
    EXPECT_FALSE(
        App::GeometryCache::loadEntry(_root.string(), "../../x", false, brpOut, mapOut)
    );
}

TEST_F(GeometryCacheTest, missingEntryIsMiss)
{
    const std::string fp = App::GeometryCache::sha256Hex("no-such-entry");
    EXPECT_FALSE(App::GeometryCache::entryExists(_root.string(), fp, false));
    std::string brpOut;
    std::string mapOut;
    EXPECT_FALSE(
        App::GeometryCache::loadEntry(_root.string(), fp, false, brpOut, mapOut)
    );
}

TEST_F(GeometryCacheTest, emptyBrpIsMiss)
{
    const std::string fp = App::GeometryCache::sha256Hex("empty-brp");
    std::string dir = App::GeometryCache::entryDir(_root.string(), fp);
    fs::create_directories(dir);
    {
        std::ofstream out(dir + "/Shape.brp", std::ios::binary);
        out << "";
    }
    {
        std::ofstream out(dir + "/Shape.Map.txt", std::ios::binary);
        out << "BeginElementMap v1\n";
    }
    EXPECT_FALSE(App::GeometryCache::entryExists(_root.string(), fp, false));
}

TEST_F(GeometryCacheTest, pruneKeepsNewestUnderCap)
{
    for (int i = 0; i < 4; ++i) {
        std::string fp = App::GeometryCache::sha256Hex("entry-" + std::to_string(i));
        std::string brp(100, static_cast<char>('a' + i));
        ASSERT_TRUE(
            App::GeometryCache::storeEntry(_root.string(), fp, false, brp, "m")
        );
    }
    // 4 entries of ~101 bytes each; cap at 250 keeps the 2 newest.
    App::GeometryCache::prune(_root.string(), 250);
    int remaining = 0;
    for (int i = 0; i < 4; ++i) {
        std::string fp = App::GeometryCache::sha256Hex("entry-" + std::to_string(i));
        if (App::GeometryCache::entryExists(_root.string(), fp, false)) {
            ++remaining;
        }
    }
    EXPECT_THAT(remaining, Eq(2));
    // The newest two survive (entries 2 and 3 were stored last).
    EXPECT_TRUE(
        App::GeometryCache::entryExists(
            _root.string(), App::GeometryCache::sha256Hex("entry-3"), false
        )
    );
    EXPECT_TRUE(
        App::GeometryCache::entryExists(
            _root.string(), App::GeometryCache::sha256Hex("entry-2"), false
        )
    );
}

// NOLINTEND(readability-magic-numbers)
