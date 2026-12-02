"""Describe the seven source-linked films without publishing draft media.

This command only prints a plan. It does not alter the public manifest, copy
media, attest to review, or create links on the site.
"""
import json

from validate import inspect_scripts


def build_plan():
    entries = []
    for film in inspect_scripts():
        pages = film['source']['pages']
        identity = film['id']
        entries.append({
            'id': identity,
            'title_fa': film['title_fa'],
            'session': film['source']['session'],
            'pages': pages,
            'source': film['source'],
            'attribution': 'Danna Gurari · Spring 2026',
            'reader': {
                'kind': 'animations',
                'route': f'animations/{identity}/',
                'return': 'origin_slide',
                'next_page': pages[-1] + 1,
            },
            'expected_media': {
                'video': f'assets/media/{identity}.mp4',
                'captions': f'assets/media/{identity}.fa.vtt',
                'caption_language': 'fa',
            },
            'publication_status': 'not_published',
            'quality_status': 'not_assessed',
        })
    return {'schema_version': 1, 'status': 'planning_only', 'films': entries}


def main():
    print(json.dumps(build_plan(), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
