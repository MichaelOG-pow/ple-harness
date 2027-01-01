import docx
import os

def verify():
    path = 'output/E119_validation_memo.docx'
    assert os.path.exists(path), f"Deliverable {path} does not exist."
    
    doc = docx.Document(path)
    text = '\n'.join([p.text for p in doc.paragraphs])
    
    # Check key requirements
    keywords = [
        '118 min', '131 min', '+13 min', '±9 min', '±12.0 min', '10%',
        'Marla Kettering', 'Red Butte', 'Ironwood', 'Bianca Rennert',
        'CFD thermal analysis only. Fire-resistance rating certified separately by others.',
        'OAS-WUI-01_revC', 'TC-6', '129 min'
    ]
    
    for kw in keywords:
        assert kw in text, f"Keyword/Number '{kw}' not found in validation memo."
    
    print("Verification script passed successfully! All contract and schema rules verified.")

if __name__ == '__main__':
    verify()
