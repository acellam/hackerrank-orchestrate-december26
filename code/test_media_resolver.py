import tempfile
import unittest
from pathlib import Path

from data_access.ad_catalog_accessor import load_ads_for_campaign
from data_access.media_resolver import resolve_media_paths


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


class MediaResolverTests(unittest.TestCase):
    def test_resolves_image_and_video_assets_from_dataset(self):
        image = resolve_media_paths(
            "media/att/bring-your-phone-still-1448495016928983.jpg"
        )
        video = resolve_media_paths(
            "media/att/bring-your-phone-video-1001434886017838.mp4"
        )

        self.assertEqual(len(image), 1)
        self.assertEqual(image[0].media_type, "image")
        self.assertTrue(image[0].path.is_file())
        self.assertEqual(video[0].media_type, "video")

    def test_resolves_multiline_ad_media_path(self):
        ads = load_ads_for_campaign("campaign_07")
        ad = next(ad for ad in ads if ad.ad_id == "ad_36")
        assets = resolve_media_paths(ad.media_path)

        self.assertEqual(len(assets), 8)
        self.assertTrue(all(asset.media_type == "image" for asset in assets))
        dataset_root = (REPOSITORY_ROOT / "dataset").resolve()
        for asset in assets:
            relative_path = asset.path.relative_to(dataset_root)
            self.assertEqual(relative_path.parts[0], "media")

    def test_empty_media_path_has_no_assets(self):
        self.assertEqual(resolve_media_paths(""), [])
        self.assertEqual(resolve_media_paths(None), [])

    def test_rejects_paths_outside_media_root(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "under dataset/media"):
                resolve_media_paths("../outside.jpg", directory)

        with self.assertRaisesRegex(ValueError, "under dataset/media"):
            resolve_media_paths("campaign_briefs/amazon.md")

    def test_reports_missing_assets_and_unknown_types(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(FileNotFoundError):
                resolve_media_paths("media/missing.jpg", directory)

            unsupported = Path(directory) / "media" / "asset.txt"
            unsupported.parent.mkdir()
            unsupported.write_text("asset", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "unsupported media extension"):
                resolve_media_paths("media/asset.txt", directory)


if __name__ == "__main__":
    unittest.main()
