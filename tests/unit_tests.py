"""unittest tests that do not require a live Drupal."""

import argparse
import ast
import contextlib
import csv
import io
import sys
import os
from datetime import timedelta
from pathlib import Path
from unittest import mock

import requests
from ruamel.yaml import YAML
import collections
import json
import logging
import tempfile
import unittest

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import workbench_utils
from WorkbenchConfig import WorkbenchConfig


class TestCompareStings(unittest.TestCase):

    def test_strings_match(self):
        res = workbench_utils.compare_strings("foo", "foo  ")
        self.assertTrue(res)
        res = workbench_utils.compare_strings("foo", "Foo")
        self.assertTrue(res)
        res = workbench_utils.compare_strings("foo", "Foo#~^.")
        self.assertTrue(res)
        res = workbench_utils.compare_strings("foo bar baz", "foo   bar baz")
        self.assertTrue(res)
        res = workbench_utils.compare_strings(
            "Lastname,Firstname", "Lastname, Firstname"
        )
        self.assertTrue(res)
        res = workbench_utils.compare_strings(
            "لدولي العاشر ليونيكود--", "لدولي, العاشر []ليونيكود"
        )
        self.assertTrue(res)

    def test_strings_do_not_match(self):
        res = workbench_utils.compare_strings("foo", "foot")
        self.assertFalse(res)


class TestCsvRecordHasher(unittest.TestCase):

    def test_hasher(self):
        csv_record = collections.OrderedDict()
        csv_record["one"] = "eijco87we "
        csv_record["two"] = "jjjclsle300sloww"
        csv_record["three"] = "pppzzffr46wkkw"
        csv_record["four"] = "لدولي, العاشر []ليونيكود"
        csv_record["four"] = ""
        csv_record["six"] = 5

        md5hash = workbench_utils.get_csv_record_hash(csv_record)
        self.assertEqual(md5hash, "bda4013d3695a98cd56d4d2b6a66fb4c")


class TestSplitGeolocationString(unittest.TestCase):

    def test_split_geolocation_string_single(self):
        config = {"subdelimiter": "|"}
        res = workbench_utils.split_geolocation_string(config, "49.16667, -123.93333")
        self.assertDictEqual(res[0], {"lat": "49.16667", "lng": "-123.93333"})

    def test_split_geolocation_string_multiple(self):
        config = {"subdelimiter": "|"}
        res = workbench_utils.split_geolocation_string(
            config, "30.16667, -120.93333|50.1,-120.5"
        )
        self.assertDictEqual(res[0], {"lat": "30.16667", "lng": "-120.93333"})
        self.assertDictEqual(res[1], {"lat": "50.1", "lng": "-120.5"})

    def test_split_geolocation_string_multiple_at_sign(self):
        config = {"subdelimiter": "@"}
        res = workbench_utils.split_geolocation_string(
            config, "49.16667, -123.93333@50.1,-120.5"
        )
        self.assertDictEqual(res[0], {"lat": "49.16667", "lng": "-123.93333"})
        self.assertDictEqual(res[1], {"lat": "50.1", "lng": "-120.5"})

    def test_split_geolocation_string_with_leading_slash(self):
        config = {"subdelimiter": "@"}
        res = workbench_utils.split_geolocation_string(
            config, r"\+49.16667, -123.93333@\+50.1,-120.5"
        )
        self.assertDictEqual(res[0], {"lat": "+49.16667", "lng": "-123.93333"})
        self.assertDictEqual(res[1], {"lat": "+50.1", "lng": "-120.5"})

    def test_split_geolocation_string_empty(self):
        config = {"subdelimiter": "|"}
        res = workbench_utils.split_geolocation_string(config, " ")
        self.assertEqual(res, [])


class TestSplitLinkString(unittest.TestCase):

    def test_split_link_string_single(self):
        config = {"subdelimiter": "|"}
        res = workbench_utils.split_link_string(
            config, "http://www.foo.bar%%Foobar website"
        )
        self.assertDictEqual(
            res[0], {"uri": "http://www.foo.bar", "title": "Foobar website"}
        )

    def test_split_geolocation_string_multiple(self):
        config = {"subdelimiter": "|"}
        res = workbench_utils.split_link_string(
            config,
            "http://foobar.net%%Foobardotnet website|http://baz.com%%Baz website",
        )
        self.assertDictEqual(
            res[0], {"uri": "http://foobar.net", "title": "Foobardotnet website"}
        )
        self.assertDictEqual(res[1], {"uri": "http://baz.com", "title": "Baz website"})

    def test_split_link_string_no_title_single(self):
        config = {"subdelimiter": "|"}
        res = workbench_utils.split_link_string(config, "http://www.foo.bar")
        self.assertDictEqual(
            res[0], {"uri": "http://www.foo.bar", "title": "http://www.foo.bar"}
        )

    def test_split_geolocation_string_no_title_multiple(self):
        config = {"subdelimiter": "|"}
        res = workbench_utils.split_link_string(
            config, "http://foobar.net|http://baz.com%%Baz website"
        )
        self.assertDictEqual(
            res[0], {"uri": "http://foobar.net", "title": "http://foobar.net"}
        )
        self.assertDictEqual(res[1], {"uri": "http://baz.com", "title": "Baz website"})


class TestSplitAuthorityLinkString(unittest.TestCase):

    def test_split_link_string_single(self):
        config = {"subdelimiter": "|"}
        res = workbench_utils.split_authority_link_string(
            config, "foo%%http://www.foo.bar%%Foobar website"
        )
        self.assertDictEqual(
            res[0],
            {"source": "foo", "uri": "http://www.foo.bar", "title": "Foobar website"},
        )

    def test_split_geolocation_string_multiple(self):
        config = {"subdelimiter": "|"}
        res = workbench_utils.split_authority_link_string(
            config,
            "bar%%http://foobar.net%%Foobardotnet website|xxx%%http://baz.com%%Baz website",
        )
        self.assertDictEqual(
            res[0],
            {
                "source": "bar",
                "uri": "http://foobar.net",
                "title": "Foobardotnet website",
            },
        )
        self.assertDictEqual(
            res[1], {"source": "xxx", "uri": "http://baz.com", "title": "Baz website"}
        )

    def test_split_link_string_no_title_single(self):
        config = {"subdelimiter": "|"}
        res = workbench_utils.split_authority_link_string(
            config, "foo%%http://www.foo.bar"
        )
        self.assertDictEqual(
            res[0], {"source": "foo", "uri": "http://www.foo.bar", "title": ""}
        )

    def test_split_geolocation_string_no_title_multiple(self):
        config = {"subdelimiter": "|"}
        res = workbench_utils.split_authority_link_string(
            config, "zzz%%http://foobar.net|rrr%%http://baz.com%%Baz website"
        )
        self.assertDictEqual(
            res[0], {"source": "zzz", "uri": "http://foobar.net", "title": ""}
        )
        self.assertDictEqual(
            res[1], {"source": "rrr", "uri": "http://baz.com", "title": "Baz website"}
        )


class TestSplitTypedRelationString(unittest.TestCase):

    def test_split_typed_relation_string_single(self):
        config = {"subdelimiter": "|"}
        res = workbench_utils.split_typed_relation_string(
            config, "relators:pht:5", "foo"
        )
        self.assertDictEqual(
            res[0],
            {"target_id": int(5), "rel_type": "relators:pht", "target_type": "foo"},
        )

    def test_split_typed_relation_alpha_numeric_string_single(self):
        config = {"subdelimiter": "|"}
        res = workbench_utils.split_typed_relation_string(
            config, "aat:300024987:5", "foo"
        )
        self.assertDictEqual(
            res[0],
            {"target_id": int(5), "rel_type": "aat:300024987", "target_type": "foo"},
        )

    def test_split_typed_relation_uri_single(self):
        config = {"subdelimiter": "|"}
        res = workbench_utils.split_typed_relation_string(
            config, "relators:art:https://foo.bar/baz", "foo"
        )
        self.assertDictEqual(
            res[0],
            {
                "target_id": "https://foo.bar/baz",
                "rel_type": "relators:art",
                "target_type": "foo",
            },
        )

    def test_split_typed_relation_uri_multiple(self):
        config = {"subdelimiter": "|"}
        res = workbench_utils.split_typed_relation_string(
            config,
            "relators:pht:https://example.com/example1|relators:con:https://example5.com/example6",
            "bar",
        )
        self.assertDictEqual(
            res[0],
            {
                "target_id": "https://example.com/example1",
                "rel_type": "relators:pht",
                "target_type": "bar",
            },
        )
        self.assertDictEqual(
            res[1],
            {
                "target_id": "https://example5.com/example6",
                "rel_type": "relators:con",
                "target_type": "bar",
            },
        )

    def test_split_typed_relation_string_single_with_delimter_in_value(self):
        config = {"subdelimiter": "|"}
        res = workbench_utils.split_typed_relation_string(
            config, "relators:pbl:London: Bar Press", "foopub"
        )
        self.assertDictEqual(
            res[0],
            {
                "target_id": "London: Bar Press",
                "rel_type": "relators:pbl",
                "target_type": "foopub",
            },
        )

    def test_split_typed_relation_string_multiple(self):
        config = {"subdelimiter": "|"}
        res = workbench_utils.split_typed_relation_string(
            config, "relators:pht:5|relators:con:10", "bar"
        )
        self.assertDictEqual(
            res[0],
            {"target_id": int(5), "rel_type": "relators:pht", "target_type": "bar"},
        )
        self.assertDictEqual(
            res[1],
            {"target_id": int(10), "rel_type": "relators:con", "target_type": "bar"},
        )

    def test_split_typed_relation_string_multiple_at_sign(self):
        config = {"subdelimiter": "@"}
        res = workbench_utils.split_typed_relation_string(
            config, "relators:pht:5@relators:con:10", "baz"
        )
        self.assertDictEqual(
            res[0],
            {"target_id": int(5), "rel_type": "relators:pht", "target_type": "baz"},
        )
        self.assertDictEqual(
            res[1],
            {"target_id": int(10), "rel_type": "relators:con", "target_type": "baz"},
        )


class TestMediaTrackString(unittest.TestCase):

    def test_split_media_track_string_single(self):
        config = {"subdelimiter": "|"}
        res = workbench_utils.split_media_track_string(
            config, "Transcript:subtitles:en:/path/to/file"
        )
        self.assertDictEqual(
            res[0],
            {
                "label": "Transcript",
                "kind": "subtitles",
                "srclang": "en",
                "file_path": "/path/to/file",
            },
        )

    def test_split_media_track_string_single_windows(self):
        config = {"subdelimiter": "|"}
        res = workbench_utils.split_media_track_string(
            config, "Foo:subtitles:en:c:/path/to/file"
        )
        self.assertDictEqual(
            res[0],
            {
                "label": "Foo",
                "kind": "subtitles",
                "srclang": "en",
                "file_path": "c:/path/to/file",
            },
        )

    def test_split_media_track_multiple(self):
        config = {"subdelimiter": "|"}
        res = workbench_utils.split_media_track_string(
            config,
            "Bar:subtitles:en:c:/path/to/file.vtt|Baz:subtitles:fr:/path/to/file2.vtt",
        )
        self.assertDictEqual(
            res[0],
            {
                "label": "Bar",
                "kind": "subtitles",
                "srclang": "en",
                "file_path": "c:/path/to/file.vtt",
            },
        )
        self.assertDictEqual(
            res[1],
            {
                "label": "Baz",
                "kind": "subtitles",
                "srclang": "fr",
                "file_path": "/path/to/file2.vtt",
            },
        )


class TestValidateMediaTrackString(unittest.TestCase):

    def test_validate_media_track_values(self):
        res = workbench_utils.validate_media_track_value(
            "Transcript:subtitles:en:c:/path/to/file.vtt"
        )
        self.assertTrue(res)

        res = workbench_utils.validate_media_track_value(
            "Transcript:captions:de:c:/path/to/file.vtt"
        )
        self.assertTrue(res)

        res = workbench_utils.validate_media_track_value(
            "Transcript:subtitles:fr:c:/path/to/file.VTT"
        )
        self.assertTrue(res)

        res = workbench_utils.validate_media_track_value(
            "Transcript:subtitles:ff:c:/path/to/file.VTT"
        )
        self.assertFalse(res)

        res = workbench_utils.validate_media_track_value(
            "Transcript:subtitles:en:c:/path/to/file.ccc"
        )
        self.assertFalse(res)

        res = workbench_utils.validate_media_track_value(
            ":subtitles:en:c:/path/to/file.VTT"
        )
        self.assertFalse(res)

        res = workbench_utils.validate_media_track_value(
            "Transcript:subtitle:en:c:/path/to/file.vtt"
        )
        self.assertFalse(res)


class TestValidateLanguageCode(unittest.TestCase):

    def test_validate_code_in_list(self):
        res = workbench_utils.validate_language_code("es")
        self.assertTrue(res)

    def test_validate_code_not_in_list(self):
        res = workbench_utils.validate_language_code("foo")
        self.assertFalse(res)


class TestValidateLatlongValue(unittest.TestCase):

    def test_validate_good_latlong_values(self):
        values = [
            "+90.0, -127.554334",
            "90.0, -127.554334",
            "-90,-180",
            "+50.25,-117.8",
            "+48.43333,-123.36667",
        ]
        for value in values:
            res = workbench_utils.validate_latlong_value(value)
            self.assertTrue(res)

    def test_validate_bad_latlong_values(self):
        values = ["+90.1 -100.111", "045, 180", "+5025,-117.8", "-123.36667"]
        for value in values:
            res = workbench_utils.validate_latlong_value(value)
            self.assertFalse(res)


class TestValidateLinkValue(unittest.TestCase):

    def test_validate_good_link_values(self):
        values = ["http://foo.com", "https://foo1.com%%Foo Hardware"]
        for value in values:
            res = workbench_utils.validate_link_value(value)
            self.assertTrue(res)

    def test_validate_bad_link_values(self):
        values = [
            "foo.com",
            "http:/foo.com",
            "file://server/folder/data.xml",
            "mailto:someone@example.com",
        ]
        for value in values:
            res = workbench_utils.validate_link_value(value)
            self.assertFalse(res)


class TestValidateAuthorityLinkValue(unittest.TestCase):

    def test_validate_good_authority_link_values(self):
        values = [
            "viaf%%http://viaf.org/viaf/10646807%%VIAF Record",
            "cash%%http://cash.org%%foo",
        ]
        for value in values:
            res = workbench_utils.validate_authority_link_value(value, ["cash", "viaf"])
            self.assertTrue(res)

    def test_validate_bad_authority_link_values(self):
        values = ["viaf%%htt://viaf.org/viaf/10646807%%VIAF Record"]
        for value in values:
            res = workbench_utils.validate_authority_link_value(value, ["cash", "viaf"])
            self.assertFalse(res)

        values = ["xcash%%http://cash.org%%foo"]
        for value in values:
            res = workbench_utils.validate_authority_link_value(value, ["cash", "viaf"])
            self.assertFalse(res)


class TestValidateNodeCreatedDateValue(unittest.TestCase):

    def test_validate_good_date_string_values(self):
        values = ["2020-11-15T23:49:22+00:00"]
        for value in values:
            res = workbench_utils.validate_node_created_date_string(value)
            self.assertTrue(res)

    def test_validate_bad_date_string_values(self):
        values = ["2020-11-15:23:49:22+00:00", "2020-11-15T:23:49:22", "2020-11-15"]
        for value in values:
            res = workbench_utils.validate_node_created_date_string(value)
            self.assertFalse(res)


class TestValidEdtfDate(unittest.TestCase):

    def test_validate_good_edtf_values(self):
        good_values = [
            "190X",
            "1900-XX",
            "1900",
            "2020-10",
            "2021-10-12",
            "2001-21",
            "2001-22",
            "2001-23",
            "2001-24",
            "2001-31",
            "193X/196X",
            "195X-01~",
            "198X?",
            "19XX?",
            "2XXX?",
            "198X~",
            "19XX~",
            "2XXX~",
            "198X%",
            "19XX%",
            "2XXX%",
            "XXXX?",
            "XXXX~",
            "XXXX%",
        ]
        for good_value in good_values:
            res = workbench_utils.validate_edtf_date(good_value)
            self.assertTrue(res, good_value)

    def test_validate_bad_edtf_values(self):
        bad_values = [
            "1900-05-45",
            "1900-13-01",
            "1900-02-31",
            "1900-00-31",
            "1900-00",
            "19000",
            "7/5/51",
            "19X?",
            "2XX%",
        ]
        for bad_value in bad_values:
            res = workbench_utils.validate_edtf_date(bad_value)
            self.assertFalse(res, bad_value)


class TestSetMediaType(unittest.TestCase):

    def setUp(self):
        yaml = YAML()
        dir_path = os.path.dirname(os.path.realpath(__file__))

        # Media types are mapped from extensions.
        types_config_file_path = os.path.join(
            dir_path, "assets", "set_media_type_test", "multi_types_config.yml"
        )
        with open(types_config_file_path, "r") as f:
            multi_types_config_file_contents = f.read()
        self.multi_types_config_yaml = yaml.load(multi_types_config_file_contents)

        # Media type is set for all media.
        type_config_file_path = os.path.join(
            dir_path, "assets", "set_media_type_test", "single_type_config.yml"
        )
        with open(type_config_file_path, "r") as f:
            single_type_config_file_contents = f.read()
        self.single_type_config_yaml = yaml.load(single_type_config_file_contents)

    def test_multi_types_set_media_type(self):
        fake_csv_record = collections.OrderedDict()
        fake_csv_record["file"] = "/tmp/foo.txt"
        res = workbench_utils.set_media_type(
            self.multi_types_config_yaml, "/tmp/foo.txt", "file", fake_csv_record
        )
        self.assertEqual(res, "sometextmedia")

        fake_csv_record = collections.OrderedDict()
        fake_csv_record["file"] = "/tmp/foo.tif"
        res = workbench_utils.set_media_type(
            self.multi_types_config_yaml, "/tmp/foo.tif", "file", fake_csv_record
        )
        self.assertEqual(res, "file")

        fake_csv_record = collections.OrderedDict()
        fake_csv_record["file"] = "/tmp/foo.tif"
        res = workbench_utils.set_media_type(
            self.multi_types_config_yaml, "/tmp/foocaps.TIF", "file", fake_csv_record
        )
        self.assertEqual(res, "file")

        fake_csv_record = collections.OrderedDict()
        fake_csv_record["file"] = "/tmp/foo.mp4"
        res = workbench_utils.set_media_type(
            self.multi_types_config_yaml, "/tmp/foo.mp4", "file", fake_csv_record
        )
        self.assertEqual(res, "video")

        fake_csv_record = collections.OrderedDict()
        fake_csv_record["file"] = "/tmp/foo.mp4"
        res = workbench_utils.set_media_type(
            self.multi_types_config_yaml, "/tmp/foocaps.MP4", "file", fake_csv_record
        )
        self.assertEqual(res, "video")

        fake_csv_record = collections.OrderedDict()
        fake_csv_record["file"] = "/tmp/foo.png"
        res = workbench_utils.set_media_type(
            self.multi_types_config_yaml, "/tmp/foo.png", "file", fake_csv_record
        )
        self.assertEqual(res, "image")

        fake_csv_record = collections.OrderedDict()
        fake_csv_record["file"] = "/tmp/foo.pptx"
        res = workbench_utils.set_media_type(
            self.multi_types_config_yaml, "/tmp/foo.pptx", "file", fake_csv_record
        )
        self.assertEqual(res, "document")

        fake_csv_record = collections.OrderedDict()
        fake_csv_record["file"] = "/tmp/foo.pptx"
        res = workbench_utils.set_media_type(
            self.multi_types_config_yaml, "/tmp/foo.Pptx", "file", fake_csv_record
        )
        self.assertEqual(res, "document")

        fake_csv_record = collections.OrderedDict()
        fake_csv_record["file"] = "/tmp/foo.xxx"
        res = workbench_utils.set_media_type(
            self.multi_types_config_yaml, "/tmp/foo.xxx", "file", fake_csv_record
        )
        self.assertEqual(res, "file")

        fake_csv_record = collections.OrderedDict()
        fake_csv_record["file"] = "/tmp/foo.wp"
        res = workbench_utils.set_media_type(
            self.multi_types_config_yaml, "/tmp/foo.wp", "file", fake_csv_record
        )
        self.assertEqual(res, "document")

        fake_csv_record = collections.OrderedDict()
        fake_csv_record["file"] = "/tmp/foo.ogg"
        res = workbench_utils.set_media_type(
            self.multi_types_config_yaml, "/tmp/foo.ogg", "file", fake_csv_record
        )
        self.assertEqual(res, "video")

        fake_csv_record = collections.OrderedDict()
        fake_csv_record["file"] = "/tmp/xxx.foo"
        res = workbench_utils.set_media_type(
            self.multi_types_config_yaml, "/tmp/xxx.foo", "file", fake_csv_record
        )
        self.assertEqual(res, "foomedia")

        fake_csv_record = collections.OrderedDict()
        fake_csv_record["file"] = "https://youtu.be/xxxx"
        res = workbench_utils.set_media_type(
            self.multi_types_config_yaml,
            "https://youtu.be/xxxx",
            "file",
            fake_csv_record,
        )
        self.assertEqual(res, "remote_video")

        fake_csv_record = collections.OrderedDict()
        fake_csv_record["file"] = "https://vimeo.com/xxxx"
        res = workbench_utils.set_media_type(
            self.multi_types_config_yaml,
            "https://vimeo.com/xxxx",
            "file",
            fake_csv_record,
        )
        self.assertEqual(res, "remote_video")

    def test_single_type_set_media_type(self):
        fake_csv_record = collections.OrderedDict()
        fake_csv_record["file"] = "/tmp/foo.xxx"
        res = workbench_utils.set_media_type(
            self.single_type_config_yaml, "/tmp/foo.xxx", "file", fake_csv_record
        )
        self.assertEqual(res, "barmediatype")


class TestGetFieldViewerOverrideFromConditio(unittest.TestCase):

    def setUp(self):
        yaml = YAML()
        dir_path = os.path.dirname(os.path.realpath(__file__))

        # Overrides by extension.
        extensions_config_file_path = os.path.join(
            dir_path,
            "assets",
            "get_field_viewer_override_from_condition_test",
            "field_viewer_override_extensions.yml",
        )
        with open(extensions_config_file_path, "r") as f:
            extensions_config_file_contents = f.read()
        self.extensions_config_yaml = yaml.load(extensions_config_file_contents)

        # Overrides by model.
        models_config_file_path = os.path.join(
            dir_path,
            "assets",
            "get_field_viewer_override_from_condition_test",
            "field_viewer_override_models.yml",
        )
        with open(models_config_file_path, "r") as f:
            models_config_file_contents = f.read()
        self.models_config_yaml = yaml.load(models_config_file_contents)

        # Overrides when both are present in config.
        both_config_file_path = os.path.join(
            dir_path,
            "assets",
            "get_field_viewer_override_from_condition_test",
            "field_viewer_override_both.yml",
        )
        with open(both_config_file_path, "r") as f:
            both_config_file_contents = f.read()
        self.both_config_yaml = yaml.load(both_config_file_contents)

    def test_overrides_by_extension(self):
        fake_csv_record = collections.OrderedDict()
        fake_csv_record["file"] = "/tmp/foo.Tif"
        res = workbench_utils.get_field_viewer_override_from_condition(
            self.extensions_config_yaml, fake_csv_record
        )
        self.assertEqual(res, "http://openseadragon.github.io")

        fake_csv_record = collections.OrderedDict()
        fake_csv_record["file"] = "/tmp/foo.BAR"
        res = workbench_utils.get_field_viewer_override_from_condition(
            self.extensions_config_yaml, fake_csv_record
        )
        self.assertEqual(res, "made_up_term_name")

        fake_csv_record = collections.OrderedDict()
        fake_csv_record["field_viewer_override"] = "teststring"
        res = workbench_utils.get_field_viewer_override_from_condition(
            self.extensions_config_yaml, fake_csv_record
        )
        self.assertEqual(res, "teststring")

    def test_overrides_by_model(self):
        fake_csv_record = collections.OrderedDict()
        fake_csv_record["field_model"] = "Digital document"
        res = workbench_utils.get_field_viewer_override_from_condition(
            self.models_config_yaml, fake_csv_record
        )
        self.assertEqual(res, "http://mozilla.github.io/pdf.js")

        fake_csv_record = collections.OrderedDict()
        fake_csv_record["field_model"] = "DIGITAL DOCUMENT"
        res = workbench_utils.get_field_viewer_override_from_condition(
            self.models_config_yaml, fake_csv_record
        )
        self.assertEqual(res, "http://mozilla.github.io/pdf.js")

        fake_csv_record = collections.OrderedDict()
        fake_csv_record["field_model"] = "My other custom model term name"
        res = workbench_utils.get_field_viewer_override_from_condition(
            self.models_config_yaml, fake_csv_record
        )
        self.assertEqual(res, "MyCustomDisplayTermName")

        fake_csv_record = collections.OrderedDict()
        fake_csv_record["field_viewer_override"] = "MyCustomDisplayTermName"
        res = workbench_utils.get_field_viewer_override_from_condition(
            self.extensions_config_yaml, fake_csv_record
        )
        self.assertEqual(res, "MyCustomDisplayTermName")

        fake_csv_record = collections.OrderedDict()
        fake_csv_record["field_viewer_override"] = "MyCUSTOMDisplayTermName"
        res = workbench_utils.get_field_viewer_override_from_condition(
            self.extensions_config_yaml, fake_csv_record
        )
        self.assertEqual(res, "MyCUSTOMDisplayTermName")

    def test_overrides_both_present(self):
        # If both configurations for overrides are present, the one for overriding by extension pertains.
        fake_csv_record = collections.OrderedDict()
        fake_csv_record["field_model"] = "Digital document"
        fake_csv_record["file"] = "/tmp/foo.tiff"
        res = workbench_utils.get_field_viewer_override_from_condition(
            self.both_config_yaml, fake_csv_record
        )
        self.assertEqual(res, "http://openseadragon.github.io")

        fake_csv_record = collections.OrderedDict()
        fake_csv_record["field_model"] = "Digital document"
        fake_csv_record["file"] = "/tmp/foo.tiff"
        fake_csv_record["field_viewer_override"] = "MyModel term name"
        res = workbench_utils.get_field_viewer_override_from_condition(
            self.both_config_yaml, fake_csv_record
        )
        self.assertEqual(res, "MyModel term name")


class TestGetCsvFromExcel(unittest.TestCase):
    """Note: this tests the extraction of CSV data from Excel only,
    not using an Excel file as an input CSV file. That is tested
    in TestCommentedCsvs in islandora_tests.py.
    """

    def setUp(self):
        self.config = {
            "input_dir": "tests/assets/excel_test",
            "temp_dir": "tests/assets/excel_test",
            "input_csv": "test_excel_file.xlsx",
            "excel_worksheet": "Sheet1",
            "excel_csv_filename": "excel_csv.csv",
            "id_field": "id",
        }

        self.csv_file_path = os.path.join(
            self.config["input_dir"], self.config["excel_csv_filename"]
        )

    def test_get_csv_from_excel(self):
        workbench_utils.get_csv_from_excel(self.config)
        csv_data_fh = open(self.csv_file_path, "r")
        csv_data = csv_data_fh.readlines()
        csv_data_fh.close()

        self.assertEqual(len(csv_data), 5)

        fourth_row = csv_data[4]
        fourth_row_parts = fourth_row.split(",")
        self.assertEqual(fourth_row_parts[1], "Title 4")

    def tearDown(self):
        os.remove(self.csv_file_path)


class TestSqliteManager(unittest.TestCase):
    def setUp(self):
        self.config = {
            "temp_dir": tempfile.gettempdir(),
            "sqlite_db_filename": "workbench_unit_tests.db",
        }

        self.db_file_path = os.path.join(
            self.config["temp_dir"], self.config["sqlite_db_filename"]
        )

        workbench_utils.sqlite_manager(
            self.config, db_file_path=self.db_file_path, operation="create_database"
        )
        workbench_utils.sqlite_manager(
            self.config,
            db_file_path=self.db_file_path,
            operation="create_table",
            table_name="names",
            query="CREATE TABLE names (name TEXT, location TEXT)",
        )

    def test_crud_operations(self):
        workbench_utils.sqlite_manager(
            self.config,
            operation="insert",
            db_file_path=self.db_file_path,
            query="INSERT INTO names VALUES (?, ?)",
            values=("Mark", "Burnaby"),
        )
        workbench_utils.sqlite_manager(
            self.config,
            operation="insert",
            db_file_path=self.db_file_path,
            query="INSERT INTO names VALUES (?, ?)",
            values=("Mix", "Catland"),
        )
        res = workbench_utils.sqlite_manager(
            self.config,
            operation="select",
            db_file_path=self.db_file_path,
            query="select * from names",
        )
        self.assertEqual(res[0]["name"], "Mark")
        self.assertEqual(res[1]["location"], "Catland")

        workbench_utils.sqlite_manager(
            self.config,
            operation="update",
            db_file_path=self.db_file_path,
            query="UPDATE names set location = ? where name = ?",
            values=("Blank stare", "Mix"),
        )
        res = workbench_utils.sqlite_manager(
            self.config,
            operation="select",
            db_file_path=self.db_file_path,
            query="select * from names",
        )
        self.assertEqual(res[1]["location"], "Blank stare")

        workbench_utils.sqlite_manager(
            self.config,
            operation="delete",
            db_file_path=self.db_file_path,
            query="delete from names where name = ?",
            values=("Mix",),
        )
        res = workbench_utils.sqlite_manager(
            self.config,
            operation="select",
            db_file_path=self.db_file_path,
            query="select * from names",
        )
        self.assertEqual(len(res), 1)

    def test_add_column(self):
        # Add a new column.
        alter_res = workbench_utils.sqlite_manager(
            self.config,
            operation="alter_table",
            db_file_path=self.db_file_path,
            # table and column names in alter queries can't be parameterized.
            query="alter table 'names' add column 'foo' integer",
        )

        # Then confirm the new "foo" column is in the table.
        select_res = workbench_utils.sqlite_manager(
            self.config,
            operation="select",
            db_file_path=self.db_file_path,
            query="select * from pragma_table_info(?)",
            values=("names",),
        )
        self.assertEqual(select_res[2][1], "foo")

    def tearDown(self):
        os.remove(self.db_file_path)


class TestDrupalCoreVersionNumbers(unittest.TestCase):
    def test_version_numbers(self):
        minimum_core_version = tuple([8, 6])
        lower_versions = ["8.3.0", "8.5.0-alpha1", "8.5.0", "8.5.6"]
        for version in lower_versions:
            version_number = workbench_utils.convert_semver_to_number(version)
            res = version_number < minimum_core_version
            self.assertTrue(
                res, "Version number " + str(version_number) + " is greater than 8.6."
            )

        version_number = workbench_utils.convert_semver_to_number("8.6")
        self.assertTrue(version_number == minimum_core_version, "Not sure what failed.")

        higher_versions = [
            "8.6.1",
            "8.6.4",
            "8.9.14",
            "8.10.0-dev",
            "9.0",
            "9.1",
            "9.0.0-dev",
            "9.1.0-rc3",
            "9.0.2",
        ]
        for version in higher_versions:
            version_number = workbench_utils.convert_semver_to_number(version)
            res = version_number >= minimum_core_version
            self.assertTrue(
                res, "Version number " + str(version_number) + " is less than 8.6."
            )


class TestIntegrationModuleVersionNumbers(unittest.TestCase):
    def test_version_numbers(self):
        minimum_version = tuple([1, 0])
        lower_versions = ["0.9", "0.8", "0.8.0-dev"]
        for version in lower_versions:
            version_number = workbench_utils.convert_semver_to_number(version)
            res = version_number < minimum_version
            self.assertTrue(
                res, "Version number " + str(version_number) + " is greater than 1.0."
            )

        higher_versions = ["1.0.0", "1.0.1", "1.2", "1.0.1-dev", "10.0"]
        for version in higher_versions:
            version_number = workbench_utils.convert_semver_to_number(version)
            res = version_number >= minimum_version
            self.assertTrue(
                res, "Version number " + str(version_number) + " is less than 1.0."
            )

        minimum_version = tuple([1, 2])
        lower_versions = ["0.9", "0.8", "0.8.0-dev", "1.0.0", "1.0.1", "1.1", "1.1.9"]
        for version in lower_versions:
            version_number = workbench_utils.convert_semver_to_number(version)
            res = version_number < minimum_version
            self.assertTrue(
                res, "Version number " + str(version_number) + " is greater than 1.2."
            )

        higher_versions = ["1.2.1", "1.3.0", "10.0"]
        for version in higher_versions:
            version_number = workbench_utils.convert_semver_to_number(version)
            res = version_number >= minimum_version
            self.assertTrue(
                res, "Version number " + str(version_number) + " is less than 1.2."
            )


class TestDedupedFilePaths(unittest.TestCase):
    def test_deduped_file_paths(self):
        paths = [
            ["/home/foo/bar.txt", "/home/foo/bar_1.txt"],
            ["/home/foo/bar_1.txt", "/home/foo/bar_2.txt"],
            ["/tmp/dir/dog_05.zip", "/tmp/dir/dog_6.zip"],
        ]
        for path_pair in paths:
            deduped_path = workbench_utils.get_deduped_file_path(path_pair[0])
            self.assertEqual(deduped_path, path_pair[1])


class TestValueIsNumeric(unittest.TestCase):
    def test_value_is_numeric(self):
        values = ["200", "0", 999]
        for value in values:
            res = workbench_utils.value_is_numeric(value)
            self.assertTrue(res, "Value " + str(value) + " is not numeric.")

        values = ["200.23", "0.5", 999.999]
        for value in values:
            res = workbench_utils.value_is_numeric(value, allow_decimals=True)
            self.assertTrue(res, "Value " + str(value) + " is not numeric.")

    def test_value_is_not_numeric(self):
        values = ["n200", False, "999-1000"]
        for value in values:
            res = workbench_utils.value_is_numeric(value)
            self.assertFalse(res, "Value " + str(value) + " is numeric.")


class TestCleanCsvValues(unittest.TestCase):
    def test_clean_csv_values(self):
        config = {"subdelimiter": "|", "clean_csv_values_skip": []}

        csv_record = collections.OrderedDict()
        csv_record["one"] = " blsidlw  "
        csv_record["two"] = 'hheo "s7s9w9"'
        csv_record["three"] = "b‘bbbbb’"
        csv_record["four"] = "لدولي, العاشر []ليونيكود "
        newline = "\n"
        csv_record["five"] = f"{newline}new lines{newline}"
        csv_record["six"] = "a  b c    d  e"

        clean_csv_record = collections.OrderedDict()
        clean_csv_record["one"] = "blsidlw"
        clean_csv_record["two"] = 'hheo "s7s9w9"'
        clean_csv_record["three"] = "b'bbbbb'"
        clean_csv_record["four"] = "لدولي, العاشر []ليونيكود"
        clean_csv_record["five"] = "new lines"
        clean_csv_record["six"] = "a b c d e"

        csv_record = workbench_utils.clean_csv_values(config, csv_record)
        self.assertEqual(clean_csv_record, csv_record)

    def test_clean_csv_values_skip_smart_quotes(self):
        config = {"subdelimiter": "|", "clean_csv_values_skip": ["smart_quotes"]}

        csv_record = collections.OrderedDict()
        csv_record["smq1"] = "b‘bbxbbb’"

        clean_csv_record = collections.OrderedDict()
        clean_csv_record["smq1"] = "b‘bbxbbb’"

        csv_record = workbench_utils.clean_csv_values(config, csv_record)
        self.assertEqual(clean_csv_record, csv_record)

    def test_clean_csv_values_skip_spaces(self):
        config = {
            "subdelimiter": "|",
            "clean_csv_values_skip": ["inside_spaces", "outside_spaces"],
        }

        csv_record = collections.OrderedDict()
        csv_record["one"] = " blsidlw  "
        csv_record["two"] = 'hheo "s7s9w9"'
        csv_record["three"] = "b‘bbbbb’"
        csv_record["four"] = "لدولي, العاشر []ليونيكود "
        newline = "\n"
        csv_record["five"] = f"{newline}new lines{newline}"
        csv_record["six"] = "a  b c    d  e"

        clean_csv_record = collections.OrderedDict()
        clean_csv_record["one"] = " blsidlw  "
        clean_csv_record["two"] = 'hheo "s7s9w9"'
        clean_csv_record["three"] = "b'bbbbb'"
        clean_csv_record["four"] = "لدولي, العاشر []ليونيكود "
        clean_csv_record["five"] = f"{newline}new lines{newline}"
        clean_csv_record["six"] = "a  b c    d  e"

        csv_record = workbench_utils.clean_csv_values(config, csv_record)
        self.assertEqual(clean_csv_record, csv_record)

    def test_clean_csv_values_subdelimiters(self):
        # Most common case, using the default subdelimiter.
        config = {"subdelimiter": "|", "clean_csv_values_skip": []}

        csv_record = collections.OrderedDict()
        csv_record["one"] = " |blsidlw  "
        csv_record["two"] = "something|"
        csv_record["three"] = "something||"

        clean_csv_record = collections.OrderedDict()
        clean_csv_record["one"] = "blsidlw"
        clean_csv_record["two"] = "something"
        clean_csv_record["three"] = "something"

        csv_record = workbench_utils.clean_csv_values(config, csv_record)
        self.assertEqual(clean_csv_record, csv_record)

        # Non-| dubdelimiter.
        config = {"subdelimiter": "%%", "clean_csv_values_skip": []}

        csv_record = collections.OrderedDict()
        csv_record["one"] = " %%blsidlw  "
        csv_record["two"] = "something%%"

        clean_csv_record = collections.OrderedDict()
        clean_csv_record["one"] = "blsidlw"
        clean_csv_record["two"] = "something"

        csv_record = workbench_utils.clean_csv_values(config, csv_record)
        self.assertEqual(clean_csv_record, csv_record)

        # Skipping the outside whitespace and subdelimiter.
        config = {
            "subdelimiter": "|",
            "clean_csv_values_skip": ["outside_spaces", "outside_subdelimiters"],
        }

        csv_record = collections.OrderedDict()
        csv_record["one"] = " |blsidlw"
        csv_record["two"] = "something|"
        csv_record["three"] = "something||"

        clean_csv_record = collections.OrderedDict()
        clean_csv_record["one"] = " |blsidlw"
        clean_csv_record["two"] = "something|"
        clean_csv_record["three"] = "something||"

        csv_record = workbench_utils.clean_csv_values(config, csv_record)
        self.assertEqual(clean_csv_record, csv_record)


class TestValidateWeightValue(unittest.TestCase):

    def test_validate_weight_values(self):
        res = workbench_utils.validate_weight_value("002")
        self.assertTrue(res)

        res = workbench_utils.validate_weight_value("100")
        self.assertTrue(res)

        res = workbench_utils.validate_media_track_value("004a")
        self.assertFalse(res)

        res = workbench_utils.validate_media_track_value("-500")
        self.assertFalse(res)

        res = workbench_utils.validate_media_track_value("_200")
        self.assertFalse(res)

        res = workbench_utils.validate_media_track_value("page1")
        self.assertFalse(res)


class TestGetPageTitleFromTemplate(unittest.TestCase):
    def test_get_page_title_from_template(self):
        fixtures = [
            {
                "config": {"page_title_template": "$parent_title, page $weight"},
                "parent_title": "Test parent title",
                "weight": 2,
                "control": "Test parent title, page 2",
            },
            {
                "config": {"page_title_template": "$parent_title, part $weight"},
                "parent_title": "Test parent title",
                "weight": 10,
                "control": "Test parent title, part 10",
            },
            {
                "config": {"page_title_template": "section $weight"},
                "parent_title": "Foo",
                "weight": 9,
                "control": "section 9",
            },
        ]

        for fixture in fixtures:
            page_title = workbench_utils.get_page_title_from_template(
                fixture["config"], fixture["parent_title"], fixture["weight"]
            )
            self.assertEqual(fixture["control"], page_title)


class TestApplyCsvValueTemplates(unittest.TestCase):
    def test_fixed_string_templates(self):
        """Tests $csv_value and $filenamne templates. Dynamically generated template strings
        have their own test functions, below.
        """
        fixtures = [
            {
                "config": {
                    "subdelimiter": "|",
                    "csv_value_templates": [{"field_foo_1": "$csv_value, bar"}],
                    "allow_csv_value_templates_if_field_empty": [],
                    "csv_value_templates_rand_length": 5,
                },
                "row": {"title": "Title 1", "field_foo_1": "I am foo", "file": ""},
                "control": {
                    "title": "Title 1",
                    "field_foo_1": "I am foo, bar",
                    "file": "",
                },
            },
            {
                "config": {
                    "subdelimiter": "|",
                    "csv_value_templates": [{"field_foo_2": "pre-$csv_value-post"}],
                    "allow_csv_value_templates_if_field_empty": [],
                    "csv_value_templates_rand_length": 5,
                },
                "row": {
                    "title": "Title 1",
                    "field_foo_2": "I am foo",
                    "file": "foo.jpg",
                },
                "control": {
                    "title": "Title 1",
                    "field_foo_2": "pre-I am foo-post",
                    "file": "foo.jpg",
                },
            },
            {
                "config": {
                    "subdelimiter": "|",
                    "csv_value_templates": [{"field_foo_2": "pre-$file-post"}],
                    "allow_csv_value_templates_if_field_empty": [],
                    "csv_value_templates_rand_length": 5,
                },
                "row": {
                    "title": "Title 1",
                    "field_foo_2": "I am foo",
                    "file": "bar.tif",
                },
                "control": {
                    "title": "Title 1",
                    "field_foo_2": "pre-bar.tif-post",
                    "file": "bar.tif",
                },
            },
            {
                "config": {
                    "subdelimiter": "|",
                    "csv_value_templates": [{"field_foo_2": "$csv_value-$file"}],
                    "allow_csv_value_templates_if_field_empty": [],
                    "csv_value_templates_rand_length": 5,
                },
                "row": {
                    "title": "Title 1",
                    "field_foo_2": "I am a value",
                    "file": "a good movie.mov",
                },
                "control": {
                    "title": "Title 1",
                    "field_foo_2": "I am a value-a good movie.mov",
                    "file": "a good movie.mov",
                },
            },
            {
                "config": {
                    "subdelimiter": "|",
                    "csv_value_templates": [{"field_foo_2": "$csv_value-$file"}],
                    "allow_csv_value_templates_if_field_empty": [],
                    "csv_value_templates_rand_length": 5,
                },
                "row": {
                    "title": "Title 1",
                    "field_foo_1": "",
                    "field_foo_2": "I am a value",
                    "file": "a good movie.mov",
                },
                "control": {
                    "title": "Title 1",
                    "field_foo_1": "",
                    "field_foo_2": "I am a value-a good movie.mov",
                    "file": "a good movie.mov",
                },
            },
            {
                "config": {
                    "subdelimiter": "|",
                    "csv_value_templates": [
                        {
                            "field_foo_1": "$csv_value-$file",
                            "field_foo_2": "$csv_value-$file",
                        }
                    ],
                    "allow_csv_value_templates_if_field_empty": ["field_foo_1"],
                    "csv_value_templates_rand_length": 5,
                },
                "row": {
                    "title": "Title 1",
                    "field_foo_1": "",
                    "field_foo_2": "I am a value",
                    "file": "a good movie.mov",
                },
                "control": {
                    "title": "Title 1",
                    "field_foo_1": "-a good movie.mov",
                    "field_foo_2": "I am a value-a good movie.mov",
                    "file": "a good movie.mov",
                },
            },
            {
                "config": {
                    "subdelimiter": "|",
                    "csv_value_templates": [{"field_foo_2": "$csv_value-$file"}],
                    "allow_csv_value_templates_if_field_empty": [],
                    "csv_value_templates_rand_length": 5,
                },
                "row": {
                    "title": "Title 1",
                    "field_foo_2": "I am a value",
                    "file": "a good movie.mov",
                },
                "control": {
                    "title": "Title 1",
                    "field_foo_2": "I am a value-a good movie.mov",
                    "file": "a good movie.mov",
                },
            },
        ]

        for fixture in fixtures:
            output_row = workbench_utils.apply_csv_value_templates(
                fixture["config"], "csv_value_templates", fixture["row"]
            )
            self.assertEqual(fixture["control"], output_row)

    def test_fixed_string_templates_in_paged_content(self):
        """Tests $filename_without_extension and $weight templates."""
        fixtures = [
            {
                "config": {
                    "subdelimiter": "|",
                    "csv_value_templates_for_paged_content": [
                        {"field_foo_1": "$filename_without_extension, bar"}
                    ],
                    "allow_csv_value_templates_if_field_empty": [],
                    "csv_value_templates_rand_length": 5,
                },
                "row": {
                    "title": "Title 1",
                    "field_foo_1": "I am foo",
                    "file": "baz.jpg",
                    "field_weight": 1,
                },
                "control": {
                    "title": "Title 1",
                    "field_foo_1": "baz, bar",
                    "file": "baz.jpg",
                    "field_weight": 1,
                },
            },
            {
                "config": {
                    "subdelimiter": "|",
                    "csv_value_templates_for_paged_content": [
                        {"field_foo_2": "pre-$weight"}
                    ],
                    "allow_csv_value_templates_if_field_empty": [],
                    "csv_value_templates_rand_length": 5,
                },
                "row": {
                    "title": "Title 1",
                    "field_foo_2": "I am foo",
                    "file": "foo.jpg",
                    "field_weight": 2,
                },
                "control": {
                    "title": "Title 1",
                    "field_foo_2": "pre-2",
                    "file": "foo.jpg",
                    "field_weight": 2,
                },
            },
        ]

        for fixture in fixtures:
            output_row = workbench_utils.apply_csv_value_templates(
                fixture["config"],
                "csv_value_templates_for_paged_content",
                fixture["row"],
            )
            self.assertEqual(fixture["control"], output_row)

    def test_alphanumeric_string_template(self):
        fixtures = [
            {
                "config": {
                    "subdelimiter": "|",
                    "csv_value_templates": [
                        {"field_foo_2": "bar -- $random_alphanumeric_string"}
                    ],
                    "allow_csv_value_templates_if_field_empty": [],
                    "csv_value_templates_rand_length": 6,
                },
                "row": {
                    "title": "Title 1",
                    "field_foo_1": "I am foo",
                    "field_foo_2": "ha",
                    "file": "",
                },
            },
            {
                "config": {
                    "subdelimiter": "|",
                    "csv_value_templates": [
                        {"field_foo_2": "bar -- $random_alphanumeric_string"}
                    ],
                    "allow_csv_value_templates_if_field_empty": [],
                    "csv_value_templates_rand_length": 10,
                },
                "row": {
                    "title": "Title 1",
                    "field_foo_1": "I am foo",
                    "field_foo_2": "ha",
                    "file": "",
                },
            },
        ]

        for fixture in fixtures:
            rand_str_length = fixture["config"]["csv_value_templates_rand_length"]
            output_row = workbench_utils.apply_csv_value_templates(
                fixture["config"], "csv_value_templates", fixture["row"]
            )
            # Sorry for the inscrutible {{{}}} in the regex quantifier...
            self.assertRegex(
                fixture["row"]["field_foo_2"],
                f"bar -- [A-Za-z0-9]{{{rand_str_length}}}",
                "",
            )

    def test_numeric_string_template(self):
        fixtures = [
            {
                "config": {
                    "subdelimiter": "|",
                    "csv_value_templates": [
                        {"field_foo_2": "$random_number_string: xxx"}
                    ],
                    "allow_csv_value_templates_if_field_empty": [],
                    "csv_value_templates_rand_length": 5,
                },
                "row": {
                    "title": "Title 1",
                    "field_foo_1": "I am foo",
                    "field_foo_2": "ha",
                    "file": "",
                },
            },
            {
                "config": {
                    "subdelimiter": "|",
                    "csv_value_templates": [
                        {"field_foo_2": "$random_number_string: xxx"}
                    ],
                    "allow_csv_value_templates_if_field_empty": [],
                    "csv_value_templates_rand_length": 20,
                },
                "row": {
                    "title": "Title 1",
                    "field_foo_1": "I am foo",
                    "field_foo_2": "ha",
                    "file": "",
                },
            },
        ]

        for fixture in fixtures:
            rand_str_length = fixture["config"]["csv_value_templates_rand_length"]
            output_row = workbench_utils.apply_csv_value_templates(
                fixture["config"], "csv_value_templates", fixture["row"]
            )
            # Sorry about the inscrutible {{{rand_str_length}}} in the regex quantifier...
            self.assertRegex(
                fixture["row"]["field_foo_2"],
                f"[A-Za-z0-9]{{{rand_str_length}}}: xxx",
                "",
            )

    def test_uuid_template(self):
        fixtures = [
            {
                "config": {
                    "subdelimiter": "|",
                    "csv_value_templates": [{"field_foo_3": "yyy:$uuid_string"}],
                    "allow_csv_value_templates_if_field_empty": [],
                    "csv_value_templates_rand_length": 5,
                },
                "row": {
                    "title": "Title 1",
                    "field_foo_1": "I am foo",
                    "field_foo_3": "ha",
                    "file": "",
                },
            },
            {
                "config": {
                    "subdelimiter": "|",
                    "csv_value_templates": [{"field_foo_3": "ggg:$uuid_string"}],
                    "allow_csv_value_templates_if_field_empty": ["field_foo_3"],
                    "csv_value_templates_rand_length": 5,
                },
                "row": {
                    "title": "Title 1",
                    "field_foo_1": "I am foo",
                    "field_foo_3": "",
                    "file": "",
                },
            },
        ]

        for fixture in fixtures:
            output_row = workbench_utils.apply_csv_value_templates(
                fixture["config"], "csv_value_templates", fixture["row"]
            )
            self.assertRegex(
                fixture["row"]["field_foo_3"],
                "^.{3}:[a-f0-9]{8}-?[a-f0-9]{4}-?4[a-f0-9]{3}-?[89ab][a-f0-9]{3}-?[a-f0-9]{12}",
                "",
            )


class TestGetPreprocessedFilePath(unittest.TestCase):
    def test_get_preprocessed_file_path_with_extension(self):
        node_csv_record = collections.OrderedDict()
        node_csv_record["id"] = "id_0001"
        node_csv_record["file"] = (
            "https://example.com/somepathinfo/fullsize/test-filename.jpg"
        )
        node_csv_record["title"] = "Test Title"
        self.node_csv_record = node_csv_record

        self.config = {
            "task": "create",
            "id_field": "id",
            "oembed_providers": [],
            "temp_dir": tempfile.gettempdir(),
            "field_for_remote_filename": False,
        }

        path = workbench_utils.get_preprocessed_file_path(
            self.config, "file", self.node_csv_record
        )
        expected_path = os.path.join(
            self.config["temp_dir"], self.node_csv_record["id"], "test-filename.jpg"
        )
        self.assertEqual(path, expected_path)

    def test_get_preprocessed_file_path_use_node_title_for_remote_filename(self):
        node_csv_record = collections.OrderedDict()
        node_csv_record["id"] = "id_0001"
        node_csv_record["file"] = (
            "https://example.com/somepathinfo/fullsize/test-filename.jpg"
        )
        node_csv_record["title"] = "Test Title"
        self.node_csv_record = node_csv_record

        self.config = {
            "task": "create",
            "id_field": "id",
            "oembed_providers": [],
            "temp_dir": tempfile.gettempdir(),
            "field_for_remote_filename": False,
            "use_node_title_for_remote_filename": True,
        }

        path = workbench_utils.get_preprocessed_file_path(
            self.config, "file", self.node_csv_record
        )
        expected_path = os.path.join(
            self.config["temp_dir"], self.node_csv_record["id"], "Test_Title.jpg"
        )
        self.assertEqual(path, expected_path)

    def test_get_preprocessed_file_path_use_nid_in_remote_filename(self):
        node_csv_record = collections.OrderedDict()
        node_csv_record["id"] = "id_0001"
        node_csv_record["file"] = (
            "https://example.com/somepathinfo/fullsize/test-filename.jpg"
        )
        node_csv_record["title"] = "Test Title"
        self.node_csv_record = node_csv_record

        self.config = {
            "task": "create",
            "id_field": "id",
            "oembed_providers": [],
            "temp_dir": tempfile.gettempdir(),
            "field_for_remote_filename": False,
            "use_nid_in_remote_filename": True,
        }

        path = workbench_utils.get_preprocessed_file_path(
            self.config, "file", self.node_csv_record, node_id=456
        )
        expected_path = os.path.join(
            self.config["temp_dir"], self.node_csv_record["id"], "456.jpg"
        )
        self.assertEqual(path, expected_path)

    def test_get_preprocessed_file_path_field_for_remote_filename(self):
        node_csv_record = collections.OrderedDict()
        node_csv_record["id"] = "id_0001"
        node_csv_record["file"] = (
            "https://example.com/somepathinfo/fullsize/test-filename.jpg"
        )
        node_csv_record["title"] = "Test Title"
        node_csv_record["field_description"] = "A description used for testing."
        self.node_csv_record = node_csv_record

        self.config = {
            "task": "create",
            "id_field": "id",
            "oembed_providers": [],
            "temp_dir": tempfile.gettempdir(),
            "field_for_remote_filename": False,
            "field_for_remote_filename": "field_description",
        }

        path = workbench_utils.get_preprocessed_file_path(
            self.config, "file", self.node_csv_record, node_id=456
        )
        expected_path = os.path.join(
            self.config["temp_dir"],
            self.node_csv_record["id"],
            "A_description_used_for_testing.jpg",
        )
        self.assertEqual(path, expected_path)


class TestDeduplicateFieldValues(unittest.TestCase):
    def test_strings(self):
        fixtures = [
            {
                "input": ["one", "two", "two", "three"],
                "control": ["one", "two", "three"],
            },
            {
                "input": ["one", "two", "two", "three", "three"],
                "control": ["one", "two", "three"],
            },
        ]

        for fixture in fixtures:
            unique_values = workbench_utils.deduplicate_field_values(fixture["input"])
            self.assertEqual(fixture["control"], unique_values)

    def test_dictionaries(self):
        fixtures = [
            {
                "input": [{"foo": "bar"}, {"1": 2}, {"1": 2}, {"three": "four"}],
                "control": [{"foo": "bar"}, {"1": 2}, {"three": "four"}],
            },
            {
                "input": [
                    {"foo": "bar", "up": "down"},
                    {"1": 2},
                    {"three": "four"},
                    {"1": 2},
                ],
                "control": [{"foo": "bar", "up": "down"}, {"1": 2}, {"three": "four"}],
            },
            {
                "input": [
                    {"foo": {"up": "down"}},
                    {"1": 2},
                    {"three": "four"},
                    {"1": 2},
                ],
                "control": [{"foo": {"up": "down"}}, {"1": 2}, {"three": "four"}],
            },
            {
                "input": [
                    {
                        "target_type": "node",
                        "target_id": 1000,
                        "target_uuid": "a5f348bc-ee11-4055-bc9c-599b4da65819",
                        "url": "/node/1000",
                    },
                    {
                        "target_id": 1000,
                        "target_type": "node",
                        "url": "/node/1000",
                        "target_uuid": "a5f348bc-ee11-4055-bc9c-599b4da65819",
                    },
                ],
                "control": [
                    {
                        "target_id": 1000,
                        "target_type": "node",
                        "target_uuid": "a5f348bc-ee11-4055-bc9c-599b4da65819",
                        "url": "/node/1000",
                    }
                ],
            },
        ]

        for fixture in fixtures:
            unique_values = workbench_utils.deduplicate_field_values(fixture["input"])
            self.assertEqual(fixture["control"], unique_values)


class TestMimeTypeFunctions(unittest.TestCase):
    def test_mimeypes_from_extensions(self):
        config = dict({"input_dir": "."})
        fixtures = [
            {
                "file_path": "tests/assets/mime_type_test/test2.tXt",
                "mime_type": "text/plain",
            },
            {
                "file_path": "tests/assets/mime_type_test/test2.hocR",
                "mime_type": "text/vnd.hocr+html",
            },
            {
                "file_path": "tests/assets/mime_type_test/test.101910",
                "mime_type": None,
            },
            {
                "file_path": "tests/assets/mime_type_test/testtest",
                "mime_type": None,
            },
            {
                "file_path": "tests/assets/mime_type_test/test.jpg",
                "mime_type": "image/jpeg",
            },
            {
                "file_path": "tests/assets/mime_type_test/test.xml",
                "mime_type": "application/xml",
            },
        ]

        for fixture in fixtures:
            mimetype = workbench_utils.get_mimetype_from_extension(
                config, fixture["file_path"]
            )
            self.assertEqual(fixture["mime_type"], mimetype)

    def test_mimeypes_from_extensions_lazy(self):
        config = dict({"input_dir": "."})
        fixtures = [
            {
                "file_path": "tests/assets/mime_type_test/test.txt",
                "mime_type": "application/octet-stream",
            },
            {
                "file_path": "tests/assets/mime_type_test/test.hocr",
                "mime_type": "text/vnd.hocr+html",
            },
            {
                "file_path": "tests/assets/mime_type_test/test.101910",
                "mime_type": "application/octet-stream",
            },
        ]

        for fixture in fixtures:
            mimetype = workbench_utils.get_mimetype_from_extension(
                config, fixture["file_path"], lazy=True
            )
            self.assertEqual(fixture["mime_type"], mimetype)

    def test_mimeypes_from_extensions_with_configs(self):
        extensions_to_mimetypes = collections.OrderedDict()
        extensions_to_mimetypes["txt"] = "foo/bar"
        extensions_to_mimetypes[".xml"] = "foo/xml"
        config = {"input_dir": ".", "extensions_to_mimetypes": extensions_to_mimetypes}
        fixtures = [
            {
                "file_path": "tests/assets/mime_type_test/test.txt",
                "mime_type": "foo/bar",
            },
            {
                "file_path": "tests/assets/mime_type_test/test.101910",
                "mime_type": None,
            },
            {
                "file_path": "tests/assets/mime_type_test/test.hocr",
                "mime_type": "text/vnd.hocr+html",
            },
            {
                "file_path": "tests/assets/mime_type_test/test.xml",
                "mime_type": "foo/xml",
            },
        ]

        for fixture in fixtures:
            mimetype = workbench_utils.get_mimetype_from_extension(
                config, fixture["file_path"]
            )
            self.assertEqual(fixture["mime_type"], mimetype)


class TestFileIsUtf8(unittest.TestCase):
    def test_file_is_utf8(self):
        current_dir = os.path.dirname(os.path.abspath(__file__))
        input_files_dir = os.path.join(current_dir, "assets", "file_is_utf8_test")
        with os.scandir(input_files_dir) as files_to_test:
            for file_to_test in files_to_test:
                if file_to_test.name.startswith("true_"):
                    is_utf8 = workbench_utils.file_is_utf8(
                        os.path.join(input_files_dir, file_to_test)
                    )
                    self.assertEqual(is_utf8, True)

    def test_file_is_not_utf8(self):
        current_dir = os.path.dirname(os.path.abspath(__file__))
        input_files_dir = os.path.join(current_dir, "assets", "file_is_utf8_test")
        with os.scandir(input_files_dir) as files_to_test:
            for file_to_test in files_to_test:
                if file_to_test.name.startswith("false_"):
                    is_utf8 = workbench_utils.file_is_utf8(
                        os.path.join(input_files_dir, file_to_test)
                    )
                    self.assertEqual(is_utf8, False)


class TestGetCsvIdToNodeIdMapAllowedHostsSql(unittest.TestCase):
    def test_empty_csv_id_to_node_id_map_allowed_hosts(self):
        self.config = {
            "csv_id_to_node_id_map_allowed_hosts": [],
            "host": "https://localhost",
        }
        sql_snippet = workbench_utils.get_csv_id_to_node_id_map_allowed_hosts_sql(
            self.config
        )
        self.assertEqual(sql_snippet, "")

    def test_default_csv_id_to_node_id_map_allowed_hosts(self):
        # We're using localhost here as an example default; the actual default value
        # of csv_id_to_node_id_map_allowed_hosts is an empty host value ("") and the
        # value of the current "host" config setting.
        self.config = {
            "csv_id_to_node_id_map_allowed_hosts": ["", "https://localhost"],
            "host": "https://localhost",
        }
        sql_snippet = workbench_utils.get_csv_id_to_node_id_map_allowed_hosts_sql(
            self.config
        )
        self.assertEqual(
            sql_snippet, ' host is null or  host in ("https://localhost") and '
        )

    def test_multiple_hosts_csv_id_to_node_id_map_allowed_hosts(self):
        self.config = {
            "csv_id_to_node_id_map_allowed_hosts": [
                "",
                "https://localhost",
                "https://localhost-test",
            ],
            "host": "https://localhost-test",
        }
        sql_snippet = workbench_utils.get_csv_id_to_node_id_map_allowed_hosts_sql(
            self.config
        )
        self.assertEqual(
            sql_snippet,
            ' host is null or  host in ("https://localhost","https://localhost-test") and ',
        )

    def test_no_empty_csv_id_to_node_id_map_allowed_hosts(self):
        self.config = {
            "csv_id_to_node_id_map_allowed_hosts": ["https://localhost"],
            "host": "https://localhost",
        }
        sql_snippet = workbench_utils.get_csv_id_to_node_id_map_allowed_hosts_sql(
            self.config
        )
        self.assertEqual(sql_snippet, '  host in ("https://localhost") and ')


class TestPagedContentIgnoreFile(unittest.TestCase):
    def test_full_filenames(self):
        config = {"paged_content_ignore_files": ["Thumbs.db", "foo.bar"]}
        res = workbench_utils.paged_content_ignore_file(config, "thumbs.db")
        self.assertTrue(res)

        res = workbench_utils.paged_content_ignore_file(config, "Pagefile-001.tif")
        self.assertFalse(res)

    def test_extension_is_wildcard(self):
        config = {
            "paged_content_ignore_files": [
                "Thumbs.db",
                "foo.bar",
                "manifest.part.*",
                "cache.*",
            ]
        }
        res = workbench_utils.paged_content_ignore_file(config, "manifest.part.xml")
        self.assertTrue(res)

        res = workbench_utils.paged_content_ignore_file(config, "manifest.part")
        self.assertFalse(res)

        res = workbench_utils.paged_content_ignore_file(config, "foo.xml")
        self.assertFalse(res)

    def test_filename_is_wildcard(self):
        config = {
            "paged_content_ignore_files": [
                "Thumbs.db",
                "foo.bar",
                "manifest.*",
                "cache.*",
                "*.txt",
                "*.cache",
            ]
        }
        res = workbench_utils.paged_content_ignore_file(config, "xxx.tXt")
        self.assertTrue(res)

        res = workbench_utils.paged_content_ignore_file(config, "xxx.foo.txt")
        self.assertTrue(res)

        res = workbench_utils.paged_content_ignore_file(config, "xxx.cache")
        self.assertTrue(res)

        res = workbench_utils.paged_content_ignore_file(config, "xxx.fcache")
        self.assertFalse(res)

        res = workbench_utils.paged_content_ignore_file(config, "xxx.xt")
        self.assertFalse(res)

        res = workbench_utils.paged_content_ignore_file(config, "foo.xml")
        self.assertFalse(res)


def mocked_requests_get(*args, **kwargs):
    # To handle both requests.get(url) and requests.sessions.Session.get(self, url)
    if "url" in kwargs:
        url = kwargs["url"]
    elif args:
        url = args[-1]
    else:
        url = None

    class MockResponse:
        def __init__(self, json_data, status_code):
            self.json_data = json_data
            self.status_code = status_code
            self.elapsed = timedelta(seconds=0.1)

        def json(self):
            return self.json_data

        def text(self):
            return str(self.json_data)

        def raise_for_status(self):
            if self.status_code >= 400:
                raise requests.HTTPError(f"Received status code {self.status_code}")

    if url == "https://example.com/test_file.txt":
        return MockResponse(None, 200)
    elif (
        url
        == "https://example.com/entity/entity_form_display/node.islandora_object.default?_format=json"
    ):
        return MockResponse(
            {
                "type": "islandora_object",
                "name": "Islandora Object",
                "dependencies": {
                    "config": ["field.field.node.islandora_object.field_file"]
                },
            },
            200,
        )
    elif url == "https://example.com/islandora_workbench_integration/version":
        return MockResponse({"integration_module_version": "1.0.0"}, 200)
    elif url == "https://example.com/node/123?_format=json":
        return MockResponse(
            {},
            200,
        )
    else:
        return MockResponse(None, 404)


class TestGeneralTests(unittest.TestCase):

    base_config = {}
    base_config_object = None
    config_file_name = ""

    @classmethod
    def setUpClass(cls):
        """Sets up a WorkbenchConfig object with a temporary config file for testing and a patch to
        handle calls to verify the 'host' URL."""
        cls.get_patcher = mock.patch(
            "WorkbenchConfig.requests.sessions.Session.request",
            side_effect=mocked_requests_get,
        )
        cls.get_patcher.start()

        with tempfile.NamedTemporaryFile(
            mode="w+", delete=False, suffix=".yml"
        ) as temp_file:
            temp_file.write(
                "username: user\npassword: secret\ntask: create\nfield_file: file\nhost: https://example.com\n"
            )
            temp_file.flush()
            cls.config_file_name = temp_file.name
        cls.base_config_object = WorkbenchConfig(
            argparse.Namespace(
                config=cls.config_file_name, check=False, get_csv_template=False
            )
        )

    @classmethod
    def tearDownClass(cls):
        """Stops the patcher and removes the temporary config file."""
        cls.get_patcher.stop()
        if os.path.exists(cls.config_file_name):
            os.remove(cls.config_file_name)

    def setUp(self):
        """Sets up a fresh base config dictionary for each test."""
        self.base_config = self.base_config_object.get_config()

    def test_node_only(self):
        """Tests that create_file returns None if nodes_only is set in config."""
        self.base_config["nodes_only"] = True
        res = workbench_utils.create_file(
            self.base_config,
            "/some/filename.txt",
            "field_file",
            collections.OrderedDict({}),
            "123",
        )
        self.assertIsNone(res)

    def test_field_field_is_zero_length_string(self):
        """Tests that create_file returns None if the file field is a zero-length string."""
        csv_record = collections.OrderedDict()
        csv_record["field_file"] = ""
        res = workbench_utils.create_file(
            self.base_config,
            "/some/filename.txt",
            "field_file",
            csv_record,
            "123",
        )
        self.assertIsNone(res)

    @mock.patch("workbench_utils.requests.get", side_effect=mocked_requests_get)
    def test_file_field_remote_404(self, mock_get_requests):
        """Tests that create_file returns False if the remote file returns 404."""
        csv_record = collections.OrderedDict()
        csv_record["field_file"] = "test_file_missing.txt"
        csv_record["id"] = "123"
        res = workbench_utils.create_file(
            self.base_config,
            "https://example.com/test_file_missing.txt",
            "field_file",
            csv_record,
            "123",
        )
        self.assertFalse(res)

    def test_file_field_isabs_not_exist(self):
        """Tests that create_file returns False if the file does not exist with absolute filename."""
        csv_record = collections.OrderedDict()
        csv_record["field_file"] = "/some/nonexistent/filename.txt"
        csv_record["id"] = "123"
        res = workbench_utils.create_file(
            self.base_config,
            "/some/nonexistent/filename.txt",
            "field_file",
            csv_record,
            "123",
        )
        self.assertFalse(res)

    def test_file_field_file_not_exists(self):
        """Tests that create_file returns False if the file does not exist with relative filename."""
        csv_record = collections.OrderedDict()
        csv_record["field_file"] = "relative/nonexistent/filename.txt"
        csv_record["id"] = "123"
        res = workbench_utils.create_file(
            self.base_config,
            "relative/nonexistent/filename.txt",
            "field_file",
            csv_record,
            "123",
        )
        self.assertFalse(res)

    def test_set_media_type_defined(self):
        """Tests that set_media_type returns the media_type defined in config."""
        csv_record = collections.OrderedDict()
        csv_record["id"] = "123"
        self.base_config["media_type"] = "json"
        res = workbench_utils.set_media_type(
            self.base_config,
            self.config_file_name,
            "field_file",
            csv_record,
        )
        self.assertEqual("json", res)

    def test_set_media_type_undefined(self):
        """Tests that set_media_type returns 'file' if media_type is not defined in config."""
        csv_record = collections.OrderedDict()
        res = workbench_utils.set_media_type(
            self.base_config,
            self.config_file_name,
            "field_file",
            csv_record,
        )
        self.assertEqual("file", res)

    def test_get_file_hash(self):
        """Tests that get_file_hash_from_local works for various hash types."""
        expected_hashes = {
            "md5": "a63affe75ea11c2a0380b0939201eed8",
            "sha1": "ccdaf7c53048f7a5f92750df299d72f7441e7b90",
            "sha256": "754785199b6753d45a212877e065fc648ccfcbdb88117655962c8d2365f2075c",
            "sha512": False,
        }
        test_file_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "assets",
            "user-role-permissions.txt",
        )
        for hash_type, expected_hash in expected_hashes.items():
            file_hash = workbench_utils.get_file_hash_from_local(
                {}, test_file_path, hash_type
            )
            self.assertEqual(expected_hash, file_hash)

    def test_get_config(self):
        """Tests that the override loop in get_config works for things previously checked individually."""
        config_file_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "assets",
            "config_test",
            "test_complex_override.yml",
        )
        args = argparse.Namespace(
            config=config_file_path,
            check=False,
            get_csv_template=False,
        )
        config_object = WorkbenchConfig(args)
        config = config_object.get_config()
        expected_config = {
            "username": "test_user",
            "password": "test_password",
            "host": "https://example.com",
            "preprocessors": [
                {
                    "field_abstract": "/some/path/to/abstract_script.py",
                },
                {
                    "field_notes": "/some/path/to/notes_script.py",
                },
            ],
            "csv_id_to_node_id_map_allowed_hosts": ["test.instance.url"],
            "csv_id_to_node_id_map_dir": "/some/path/test",
            "csv_id_to_node_id_map_filename": "allowed_hosts.db",
            "csv_id_to_node_id_map_path": "/some/path/test/allowed_hosts.db",
            "path_to_python": "/some/path/bin/python3",
            "page_files_source_dir_field": "pages_directory",
            "paged_content_page_content_type": "some_paged_content_type",
        }
        for key, value in expected_config.items():
            if isinstance(value, dict):
                self.assertDictEqual(value, config[key])
            else:
                self.assertEqual(value, config[key])

    def test_get_config_no_paged_content_type(self):
        """Tests that the paged_content_page_content_type defaults to 'islandora_object' if not set in config."""
        config_file_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "assets",
            "config_test",
            "test_minimal_config.yml",
        )
        args = argparse.Namespace(
            config=config_file_path,
            check=False,
            get_csv_template=False,
        )
        config_object = WorkbenchConfig(args)
        config = config_object.get_config()
        self.assertEqual("islandora_object", config["paged_content_page_content_type"])

    # --- New tests replacing the removed WorkbenchConfig-level tests
    # (test_init_validate_valid / test_init_validate_invalid_content_type),
    # which tested behavior that no longer lives in WorkbenchConfig.__init__().
    # That behavior is actually two separate things, tested separately here:
    # ping_content_type()'s own URL-construction/status-code behavior, and
    # get_entity_fields()'s reaction (sys.exit) when ping_content_type()
    # reports a 404. Split this way because get_entity_fields()'s error path
    # short-circuits before ever building/fetching the actual field-config
    # response, so testing that path doesn't require mocking a realistic
    # field-JSON payload at all -- only the success path would, and that's
    # not what the original two removed tests were actually checking (their
    # own assertions matched ping_content_type()'s URL exactly, not
    # get_entity_fields()'s separate field-fetching call).

    @mock.patch("workbench_utils.issue_request")
    def test_ping_content_type_valid(self, mock_issue_request):
        """Tests that ping_content_type() returns 200 and requests the
        correct URL for a content type that exists.
        """
        fake_response = mock.Mock()
        fake_response.status_code = 200
        mock_issue_request.return_value = fake_response

        result = workbench_utils.ping_content_type(self.base_config)

        self.assertEqual(result, 200)
        expected_url = (
            f"{self.base_config['host']}/entity/entity_form_display/"
            f"node.{self.base_config['content_type']}.default?_format=json"
        )
        mock_issue_request.assert_called_with(self.base_config, "GET", expected_url)

    @mock.patch("workbench_utils.issue_request")
    def test_ping_content_type_invalid(self, mock_issue_request):
        """Tests that ping_content_type() returns 404 for a content type
        that doesn't exist. ping_content_type() itself does not raise
        SystemExit -- that's get_entity_fields()'s responsibility, tested
        separately below.
        """
        fake_response = mock.Mock()
        fake_response.status_code = 404
        mock_issue_request.return_value = fake_response

        result = workbench_utils.ping_content_type(self.base_config)

        self.assertEqual(result, 404)

    @mock.patch("workbench_utils.ping_content_type")
    def test_get_entity_fields_invalid_content_type(self, mock_ping_content_type):
        """Tests that get_entity_fields() exits with the correct error
        message when ping_content_type() reports the configured content
        type doesn't exist (404). Mocks ping_content_type() directly
        rather than issue_request, since that's the specific collaborator
        get_entity_fields() reacts to -- this test is only about that
        reaction, not about ping_content_type()'s own correctness (covered
        by the two tests above).
        """
        mock_ping_content_type.return_value = 404
        self.base_config["content_type"] = "invalid_content_type"

        with self.assertRaises(SystemExit) as exit_return:
            workbench_utils.get_entity_fields(
                self.base_config, "node", "invalid_content_type"
            )

        expected_message = (
            "Error: Content type 'invalid_content_type' does not exist on "
            f"{self.base_config['host']}."
        )
        self.assertEqual(exit_return.exception.code, expected_message)


class TestExpandUserInUtils(unittest.TestCase):
    def test_check_file_exists_expands_tilde(self):
        with mock.patch(
            "workbench_utils.os.path.isfile", return_value=True
        ) as mock_isfile:
            workbench_utils.check_file_exists({}, "~/test_file.txt")
        called_path = mock_isfile.call_args[0][0]
        self.assertFalse(called_path.startswith("~"))
        self.assertEqual(called_path, os.path.expanduser("~/test_file.txt"))


class TestDownloadFileFromDrupal(unittest.TestCase):
    def setUp(self):
        self.export_dir = tempfile.mkdtemp()
        self.config = {
            "export_file_directory": self.export_dir,
            "secure_ssl_only": True,
            "user_agent": "Islandora Workbench",
        }

    @mock.patch("workbench_utils.requests.get")
    @mock.patch(
        "workbench_utils.find_file_url_in_media",
        return_value="https://example.com/system/files/2026-10/file.jpg",
    )
    @mock.patch("workbench_utils.resolve_media_use_term_id", return_value="17")
    @mock.patch("workbench_utils.get_media_list", return_value=[{}])
    def test_download_sends_user_agent(
        self,
        mock_get_media_list,
        mock_resolve_media_use_term_id,
        mock_find_file_url_in_media,
        mock_requests_get,
    ):
        """Sites that allow Workbench by its User-Agent must see the
        configured user_agent on file downloads, as on every other request.
        """
        fake_response = mock.Mock()
        fake_response.status_code = 200
        fake_response.iter_content.return_value = [b"file content"]
        mock_requests_get.return_value = fake_response

        result = workbench_utils.download_file_from_drupal(self.config, "1")

        self.assertEqual(result, os.path.join(self.export_dir, "file.jpg"))
        self.assertEqual(
            mock_requests_get.call_args.kwargs["headers"],
            {"User-Agent": "Islandora Workbench"},
        )

    @mock.patch("workbench_utils.requests.get")
    @mock.patch(
        "workbench_utils.find_file_url_in_media",
        return_value="https://example.com/system/files/2026-10/video.mp4",
    )
    @mock.patch("workbench_utils.resolve_media_use_term_id", return_value="17")
    @mock.patch("workbench_utils.get_media_list", return_value=[{}])
    def test_download_streams_body_to_disk(
        self,
        mock_get_media_list,
        mock_resolve_media_use_term_id,
        mock_find_file_url_in_media,
        mock_requests_get,
    ):
        """A large file must reach disk in chunks, never as one in-memory
        .content, which needs about twice the file's size in memory.
        """
        fake_response = mock.Mock()
        fake_response.status_code = 200
        fake_response.iter_content.return_value = [b"first chunk, ", b"second chunk"]
        type(fake_response).content = mock.PropertyMock(
            side_effect=AssertionError("the body must not be read whole")
        )
        mock_requests_get.return_value = fake_response

        result = workbench_utils.download_file_from_drupal(self.config, "1")

        self.assertEqual(result, os.path.join(self.export_dir, "video.mp4"))
        self.assertTrue(mock_requests_get.call_args.kwargs["stream"])
        with open(result, "rb") as f:
            self.assertEqual(f.read(), b"first chunk, second chunk")

    @mock.patch("workbench_utils.requests_cache.disabled")
    @mock.patch("workbench_utils.requests.get")
    @mock.patch(
        "workbench_utils.find_file_url_in_media",
        return_value="https://example.com/system/files/2026-10/video.mp4",
    )
    @mock.patch("workbench_utils.resolve_media_use_term_id", return_value="17")
    @mock.patch("workbench_utils.get_media_list", return_value=[{}])
    def test_download_bypasses_http_cache(
        self,
        mock_get_media_list,
        mock_resolve_media_use_term_id,
        mock_find_file_url_in_media,
        mock_requests_get,
        mock_cache_disabled,
    ):
        """With enable_http_cache on, a cached response would hold the whole
        body, so the download runs with requests_cache disabled, as
        download_remote_file() does.
        """
        events = []
        cache_context = mock.MagicMock()
        cache_context.__enter__.side_effect = lambda: events.append("cache off")
        cache_context.__exit__.side_effect = lambda *args: events.append("cache on")
        mock_cache_disabled.return_value = cache_context

        fake_response = mock.Mock()
        fake_response.status_code = 200
        fake_response.iter_content.return_value = [b"file content"]

        def fake_get(*args, **kwargs):
            events.append("get")
            return fake_response

        mock_requests_get.side_effect = fake_get

        workbench_utils.download_file_from_drupal(self.config, "1")

        self.assertEqual(events, ["cache off", "get", "cache on"])

    def tearDown(self):
        for filename in os.listdir(self.export_dir):
            os.remove(os.path.join(self.export_dir, filename))
        os.rmdir(self.export_dir)


class TestViewExporterProcessViewPages(unittest.TestCase):
    """_process_view_pages() must stop when the View ignores ?page."""

    def setUp(self):
        import workbench_export

        self.workbench_export = workbench_export
        self.exporter = workbench_export.ViewExporter.__new__(
            workbench_export.ViewExporter
        )
        self.exporter.config = {"content_type": "islandora_object"}
        self.exporter.view_config = {
            "base_url": "https://example.com/node/1/members",
            "parameters": "_format=json",
        }
        self.exporter.seen_nids = set()
        self.exporter.pbar = None

    def fake_response(self, nids):
        response = mock.Mock()
        response.status_code = 200
        response.text = json.dumps(
            [
                {"nid": [{"value": nid}], "type": [{"target_id": "islandora_object"}]}
                for nid in nids
            ]
        )
        return response

    def run_pages(self, pages):
        """Serve one fake response per requested page, and stop the test
        with an error if the exporter asks for more pages than are listed."""
        requested = []

        def issue_request(config, method, url):
            requested.append(url)
            if len(requested) > len(pages):
                raise AssertionError(f"Requested more pages than expected: {url}")
            return self.fake_response(pages[len(requested) - 1])

        writer = mock.Mock()
        with (
            mock.patch.object(
                self.workbench_export, "issue_request", side_effect=issue_request
            ),
            mock.patch.object(
                self.exporter,
                "process_node_row",
                side_effect=lambda node, field_names: {
                    "node_id": node["nid"][0]["value"],
                    "title": "",
                },
            ),
            mock.patch.object(self.exporter, "execute_post_export_script"),
            mock.patch.object(self.exporter, "log_progress") as log_progress,
        ):
            self.exporter._process_view_pages(writer, ["node_id", "title"])
        return requested, writer, log_progress

    def test_stops_when_a_page_repeats_the_previous_page(self):
        """A View display with no pager returns the same nodes for every page,
        so no page is ever empty."""
        requested, writer, log_progress = self.run_pages([[3, 4], [3, 4]])

        self.assertEqual(len(requested), 2)
        self.assertEqual(writer.writerow.call_count, 2)
        warnings = [
            call
            for call in log_progress.call_args_list
            if call.kwargs.get("level") == logging.WARNING
        ]
        self.assertEqual(len(warnings), 1)
        self.assertIn(
            "Stopped reading the View at page 1 because it returned the same 2 node(s) as the page before it",
            warnings[0].args[0],
        )

    def test_stops_when_a_page_repeats_the_previous_page_in_another_order(self):
        requested, writer, log_progress = self.run_pages([[3, 4], [4, 3]])

        self.assertEqual(len(requested), 2)
        self.assertEqual(writer.writerow.call_count, 2)

    def test_reads_every_page_of_a_paged_view(self):
        requested, writer, log_progress = self.run_pages([[3, 4], [5], []])

        self.assertEqual(len(requested), 3)
        self.assertEqual(writer.writerow.call_count, 3)
        for call in log_progress.call_args_list:
            self.assertNotEqual(call.kwargs.get("level"), logging.WARNING)


class TestCheckInputMediaTypeCheck(unittest.TestCase):
    """check_input() verifies the media type of each row's 'file' value, so it
    must skip that check when the CSV has no 'file' column (#1147), as it skips
    the file existence checks before it.
    """

    def setUp(self):
        self.input_dir = tempfile.mkdtemp()
        self.config_file_name = os.path.join(self.input_dir, "update_media.yml")
        with open(self.config_file_name, "w") as config_file:
            config_file.write(
                "task: update_media\nhost: https://example.com\nusername: user\n"
                + f"password: secret\ninput_dir: {self.input_dir}\n"
                + "input_csv: input.csv\nmedia_type: image\n"
                + f"log_file_path: {os.path.join(self.input_dir, 'workbench.log')}\n"
            )
        self.args = argparse.Namespace(
            config=self.config_file_name,
            check=True,
            get_csv_template=False,
            contactsheet=False,
        )

    def run_check_input(self, csv_data):
        with open(os.path.join(self.input_dir, "input.csv"), "w") as csv_file:
            csv_file.write(csv_data)
        response = mock.Mock(status_code=200, headers={}, text="{}")
        response.json.return_value = {}
        with mock.patch(
            "WorkbenchConfig.requests.sessions.Session.request",
            side_effect=mocked_requests_get,
        ):
            config = WorkbenchConfig(self.args).get_config()
        with (
            mock.patch("workbench_utils.issue_request", return_value=response),
            mock.patch("workbench_utils.check_integration_module_version"),
            mock.patch("workbench_utils.get_entity_fields", return_value=[]),
            mock.patch("workbench_utils.get_field_definitions", return_value={}),
            mock.patch(
                "workbench_utils.ping_media_bundle", return_value=200
            ) as mock_ping_media_bundle,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            with self.assertRaises(SystemExit) as exit_context:
                workbench_utils.check_input(config, self.args)
        # check_input() ends a successful --check with sys.exit(0).
        self.assertEqual(exit_context.exception.code, 0)
        return mock_ping_media_bundle

    def test_csv_without_file_column(self):
        mock_ping_media_bundle = self.run_check_input("media_id,status\n123,1\n")
        mock_ping_media_bundle.assert_not_called()

    def test_csv_with_file_column(self):
        with open(os.path.join(self.input_dir, "image.jpg"), "w") as image_file:
            image_file.write("")
        mock_ping_media_bundle = self.run_check_input("media_id,file\n123,image.jpg\n")
        mock_ping_media_bundle.assert_called_once()

    def tearDown(self):
        for filename in os.listdir(self.input_dir):
            os.remove(os.path.join(self.input_dir, filename))
        os.rmdir(self.input_dir)


def load_update_media_function():
    """Loads update_media() from the workbench script without running the script.

    The script runs a task as soon as it is executed, so this compiles only its
    imports and function definitions.
    """
    script_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "workbench"
    )
    with open(script_path) as script_file:
        tree = ast.parse(script_file.read(), script_path)
    tree.body = [
        node
        for node in tree.body
        if isinstance(node, (ast.Import, ast.ImportFrom, ast.FunctionDef))
    ]
    namespace = {"__name__": "workbench_script"}
    exec(compile(tree, script_path, "exec"), namespace)
    return namespace


class TestUpdateMediaTrackFiles(unittest.TestCase):
    """update_media uploads the files named in a media track column (e.g. field_track)
    to the media type's track field and attaches them in the PATCH request (#1110).
    """

    existing_track = {
        "target_id": 410,
        "label": "Old captions",
        "kind": "captions",
        "srclang": "en",
    }

    def setUp(self):
        self.input_dir = tempfile.mkdtemp()
        with open(os.path.join(self.input_dir, "captions.vtt"), "w") as vtt_file:
            vtt_file.write("WEBVTT\n")
        self.uploads = []
        self.deletes = []
        self.patches = []
        self.track_cardinality = -1

    def tearDown(self):
        for filename in os.listdir(self.input_dir):
            os.remove(os.path.join(self.input_dir, filename))
        os.rmdir(self.input_dir)

    def get_config(self, extra_config=""):
        config_file_name = os.path.join(self.input_dir, "update_media.yml")
        with open(config_file_name, "w") as config_file:
            config_file.write(
                "task: update_media\nhost: https://example.com\nusername: user\n"
                + f"password: secret\ninput_dir: {self.input_dir}\n"
                + "input_csv: input.csv\nmedia_type: video\n"
                + "standalone_media_url: true\n"
                + extra_config
            )
        args = argparse.Namespace(
            config=config_file_name, check=False, get_csv_template=False
        )
        with mock.patch(
            "WorkbenchConfig.requests.sessions.Session.request",
            side_effect=mocked_requests_get,
        ):
            config = WorkbenchConfig(args).get_config()
        return config, args

    def response(self, status_code, body=None):
        response = mock.Mock(status_code=status_code, text=json.dumps(body))
        response.json.return_value = body
        return response

    def fake_issue_request(
        self, config, method, path, headers=None, json_data=None, data=None, query=None
    ):
        """Stands in for a Drupal site with one video media (ID 252), attached to
        node 81, that already has a track file (file ID 410). The video media type
        accepts uploads of .vtt files only in its track field."""
        if method == "GET" and path.endswith("/media/252?_format=json"):
            return self.response(
                200,
                {
                    "bundle": [{"target_id": "video"}],
                    "field_media_of": [{"target_id": 81}],
                    "field_track": [self.existing_track],
                },
            )
        if method == "GET" and path.endswith("/entity/media_type/video?_format=json"):
            return self.response(200, {"new_revision": False})
        if method == "POST" and path.startswith("/file/upload/media/video/"):
            self.uploads.append(path)
            if path.startswith("/file/upload/media/video/field_track?"):
                return self.response(201, {"fid": [{"value": 500}]})
            return self.response(422, {"message": "Only mp4 avi mov are allowed."})
        if method == "DELETE" and "/entity/file/" in path:
            self.deletes.append(path)
            return self.response(204)
        if method == "PATCH" and path.endswith("/media/252?_format=json"):
            self.patches.append(json_data)
            return self.response(200, json_data)
        raise AssertionError(f"Unexpected request: {method} {path}")

    def run_update_media(self, csv_data, extra_config="", create_file=None):
        config, args = self.get_config(extra_config)
        workbench = load_update_media_function()
        workbench["config"] = config
        workbench["args"] = args
        workbench["issue_request"] = self.fake_issue_request
        workbench["get_csv_data"] = lambda config: csv.DictReader(io.StringIO(csv_data))
        workbench["ping_media"] = (
            lambda config, mid, method="HEAD", return_json=False: (
                json.dumps({"field_track": [self.existing_track]})
                if method == "GET"
                else True
            )
        )
        workbench["get_field_definitions"] = lambda config, entity_type, bundle: {
            "field_track": {
                "field_type": "media_track",
                "cardinality": self.track_cardinality,
            }
        }
        if create_file is not None:
            workbench["create_file"] = create_file
        with (
            mock.patch("workbench_utils.issue_request", self.fake_issue_request),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            workbench["update_media"]()

    def test_replace_track_file(self):
        self.run_update_media(
            "media_id,field_track\n252,Captions:captions:en:captions.vtt\n"
        )
        self.assertEqual(
            self.uploads, ["/file/upload/media/video/field_track?_format=json"]
        )
        self.assertEqual(
            self.deletes, ["https://example.com/entity/file/410?_format=json"]
        )
        self.assertEqual(len(self.patches), 1)
        self.assertEqual(
            self.patches[0]["field_track"],
            [
                {
                    "target_id": 500,
                    "target_type": "file",
                    "label": "Captions",
                    "kind": "captions",
                    "srclang": "en",
                }
            ],
        )

    def test_track_field_keeps_uploaded_file_ids(self):
        """With the upload already directed at the track field, the PATCH request must
        still carry the uploaded file's ID, or Drupal empties the field."""
        self.run_update_media(
            "media_id,field_track\n252,Captions:captions:en:captions.vtt\n",
            extra_config="media_file_fields:\n  - video: field_track\n",
        )
        self.assertEqual(len(self.patches), 1)
        self.assertEqual(self.patches[0]["field_track"][0]["target_id"], 500)

    def test_track_file_with_windows_path(self):
        create_file = mock.Mock(return_value=500)
        self.run_update_media(
            "media_id,field_track\n252,Captions:captions:en:C:\\tracks\\captions.vtt\n",
            create_file=create_file,
        )
        self.assertEqual(create_file.call_args.args[1], "C:\\tracks\\captions.vtt")
        self.assertEqual(self.patches[0]["field_track"][0]["target_id"], 500)

    def test_track_file_for_media_type_without_track_field(self):
        config, args = self.get_config()
        # update_media() uses the media_id column as the ID field.
        config["id_field"] = "media_id"
        csv_record = collections.OrderedDict({"media_id": "252"})
        with mock.patch("workbench_utils.issue_request", self.fake_issue_request):
            res = workbench_utils.create_file(
                config,
                "captions.vtt",
                "field_track",
                csv_record,
                "81",
                track_media_type="image",
            )
        self.assertFalse(res)
        self.assertEqual(self.uploads, [])

    def test_delete_mode_clears_track_field(self):
        self.run_update_media(
            "media_id,field_track\n252,\n", extra_config="update_mode: delete\n"
        )
        self.assertEqual(self.uploads, [])
        self.assertEqual(self.patches[0]["field_track"], [])

    def test_delete_mode_clears_track_field_with_a_value_in_the_csv(self):
        """In "delete" mode the CSV value doesn't matter: the field is cleared."""
        self.run_update_media(
            "media_id,field_track\n252,Captions:captions:en:captions.vtt\n",
            extra_config="update_mode: delete\n",
        )
        self.assertEqual(self.patches[0]["field_track"], [])

    def test_more_track_files_than_the_field_allows(self):
        """Extra track files are dropped, with a warning, as for other fields, so
        Drupal doesn't refuse the update after the old track file is deleted."""
        self.track_cardinality = 1
        with open(os.path.join(self.input_dir, "subtitles.vtt"), "w") as vtt_file:
            vtt_file.write("WEBVTT\n")
        with self.assertLogs(level="WARNING") as logs:
            self.run_update_media(
                "media_id,field_track\n252,Captions:captions:en:captions.vtt"
                + "|Sous-titres:subtitles:fr:subtitles.vtt\n"
            )
        self.assertEqual(
            self.uploads, ["/file/upload/media/video/field_track?_format=json"]
        )
        self.assertEqual(len(self.patches[0]["field_track"]), 1)
        self.assertEqual(self.patches[0]["field_track"][0]["srclang"], "en")
        self.assertIn("maximum number of allowed values (1)", logs.output[0])

    def test_successful_update_is_logged(self):
        """A media that Drupal updated is recorded in the log, not only printed."""
        with self.assertLogs(level="INFO") as logs:
            self.run_update_media(
                "media_id,field_track\n252,Captions:captions:en:captions.vtt\n"
            )
        self.assertIn(
            "INFO:root:Media https://example.com/media/252 updated.", logs.output
        )


if __name__ == "__main__":
    unittest.main()
