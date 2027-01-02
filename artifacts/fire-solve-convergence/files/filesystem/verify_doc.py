import docx

def verify_document():
    path = '/filesystem/CFDME-2025-041_transient_solve_disposition_revA.docx'
    doc = docx.Document(path)
    text = '\n'.join([p.text for p in doc.paragraphs])
    for table in doc.tables:
        for row in table.rows:
            text += '\n' + ' | '.join([cell.text for cell in row.cells])
            
    print('Total paragraphs:', len(doc.paragraphs))
    print('Total tables:', len(doc.tables))
    print('Total word count approx:', len(text.split()))
    
    # Check key requirements
    checks = [
        ('10/10/2025', 'Date 10/10/2025'),
        ('3.00e-04', 'Residual plateau Ux'),
        ('1.15 s', 'Puffing period'),
        ('0.87 Hz', 'Puffing frequency'),
        ('0.00%', 'Frequency closeness percentage'),
        ('No', 'Steady solution existence'),
        ('fireFoam', 'Authorized solver fireFoam'),
        ('0.0400 s', 'Write interval'),
        ('60.00 s', 'Shortest end time'),
        ('8h 37m', 'Solver wall clock one case'),
        ('51h 42m', 'Solver wall clock full matrix'),
        ('6h 41m', 'Attempt 3 consumption'),
        ('OAS-WUI-01_revC', 'Mesh / geometry of record'),
        ('D*/dx = 7.52', 'Plume resolution index'),
        ('84.00%', 'Pope resolved-TKE fraction'),
        ('CFD thermal analysis', 'Stamp boundary language')
    ]
    
    all_passed = True
    for term, desc in checks:
        if term in text:
            print(f'[PASS] {desc} found ("{term}")')
        else:
            print(f'[FAIL] {desc} NOT found ("{term}")')
            all_passed = False
            
    if all_passed:
        print('\nVERIFICATION SCRIPT PASSED: All required contract rules and parameters are present.')
    else:
        print('\nVERIFICATION SCRIPT FAILED: Some required items are missing.')

if __name__ == '__main__':
    verify_document()
