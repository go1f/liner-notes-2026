"""Build the native macOS exporter and pair poster images into a Live Photo."""
import argparse
import hashlib
import platform
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

PROJECT = Path(__file__).resolve().parents[1]

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('images', nargs='*', type=Path, help='Images in playback order; defaults to output/01-*.png through 08-*.png')
    ap.add_argument('--input-dir', type=Path, default=PROJECT/'output')
    ap.add_argument('--output', type=Path, default=PROJECT/'output/live-photo')
    ap.add_argument('--cover', type=int, default=1, help='1-based index in image order')
    ap.add_argument('--duration', type=float, default=3.0, help='2–6 seconds; default 3')
    ap.add_argument('--width', type=int, default=1080, help='Even output width; aspect ratio follows cover')
    ap.add_argument('--transition', choices=('cut', 'fade'), default='cut', help='cut or short crossfade; image order never changes')
    args = ap.parse_args()
    if platform.system() != 'Darwin':
        ap.error('Live Photo export currently requires macOS and Apple Command Line Tools.')
    compiler = shutil.which('swiftc')
    if not compiler:
        ap.error('swiftc not found. Install Apple Command Line Tools with xcode-select --install.')
    images = args.images or sorted(args.input_dir.glob('[0-9][0-9]-*.png'))
    if not 2 <= len(images) <= 30:
        ap.error('Provide 2–30 images, or render the posters first.')
    if not 1 <= args.cover <= len(images):
        ap.error('--cover must refer to an input image, counting from 1.')
    source = PROJECT/'native/LivePhoto.swift'
    digest = hashlib.sha256(source.read_bytes() + platform.machine().encode()).hexdigest()[:16]
    cache = PROJECT/'output/.native'
    cache.mkdir(parents=True, exist_ok=True)
    binary = cache/f'live-photo-{digest}'
    if not binary.exists():
        print('Building macOS Live Photo exporter…', flush=True)
        result = subprocess.run([compiler, '-swift-version', '5', '-O', str(source), '-o', str(binary)], capture_output=True, text=True)
        if result.returncode:
            sys.stderr.write(result.stderr)
            raise SystemExit(result.returncode)
    subprocess.run([str(binary), '--output', str(args.output), '--cover', str(args.cover),
                    '--duration', str(args.duration), '--width', str(args.width), '--transition', args.transition,
                    *[str(p) for p in images]], check=True)
    (args.output/'IMPORT.txt').write_text(
        'LINER NOTES · Live Photo\n\n'
        '1. 在 macOS「照片」中同时导入 LINER-NOTES.JPG 和 LINER-NOTES.MOV。\n'
        '2. 确认显示 LIVE 后，从「照片」通过 AirDrop 发送到 iPhone，或使用 iCloud 照片同步。\n'
        '3. 两个文件是同一张实况照片的配对资源，不要改配对标识或只传 JPG。\n\n'
        'PhotoKit 验证结果见 validation.json；最终传输后的效果仍需在目标设备确认。\n'
        f'视频按输入顺序播放，切换效果：{args.transition}；封面选择不会改变图片顺序。\n', encoding='utf-8')
    archive = args.output/'live-photo.zip'
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as z:
        for name in ('LINER-NOTES.JPG', 'LINER-NOTES.MOV', 'validation.json', 'IMPORT.txt'):
            z.write(args.output/name, name)
    print(f'Live Photo package: {archive}')

if __name__ == '__main__':
    main()
