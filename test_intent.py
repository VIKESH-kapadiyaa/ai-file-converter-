import sys
sys.path.insert(0, 'backend')
from intent_detector import detect_intent

tests = [
    ('convert this to pdf', 'pdf'),
    ('i need a docx version', 'docx'),
    ('turn it into excel', 'xlsx'),
    ('give me a text file', 'txt'),
    ('change format to csv', 'csv'),
    ('make it a presentation', 'pptx'),
]

passed = 0
for cmd, expected in tests:
    result = detect_intent(cmd)
    status = 'PASS' if result == expected else 'FAIL'
    if result == expected:
        passed += 1
    print(f'[{status}] "{cmd}" -> {result} (expected {expected})')

print(f'\nResults: {passed}/{len(tests)} passed')
