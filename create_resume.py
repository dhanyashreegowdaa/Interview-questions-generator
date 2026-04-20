import zipfile

docx_path = r'C:\Users\LENOVO\Downloads\resume-ace-main (2)\resume-ace-main\sample_resume.docx'

document_xml = '''<?xml version="1.0" encoding="UTF-8"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body>
    <w:p><w:r><w:t>JOHN DOE - Senior Software Engineer</w:t></w:r></w:p>
    <w:p><w:r><w:t>Email: john.doe@example.com | Phone: +1-555-0123</w:t></w:r></w:p>
    <w:p><w:r><w:t>PROFESSIONAL SUMMARY</w:t></w:r></w:p>
    <w:p><w:r><w:t>Experienced full-stack engineer with 5 years in Python, JavaScript, React, FastAPI, and cloud technologies.</w:t></w:r></w:p>
    <w:p><w:r><w:t>TECHNICAL SKILLS</w:t></w:r></w:p>
    <w:p><w:r><w:t>Languages: Python, JavaScript, TypeScript, Java, SQL</w:t></w:r></w:p>
    <w:p><w:r><w:t>Backend: FastAPI, Django, Node.js, Express</w:t></w:r></w:p>
    <w:p><w:r><w:t>Databases: PostgreSQL, MongoDB, Redis</w:t></w:r></w:p>
    <w:p><w:r><w:t>Cloud: AWS, Docker, Kubernetes</w:t></w:r></w:p>
    <w:p><w:r><w:t>PROFESSIONAL EXPERIENCE</w:t></w:r></w:p>
    <w:p><w:r><w:t>Senior Software Engineer at Tech Corp (2021-Present)</w:t></w:r></w:p>
    <w:p><w:r><w:t>Led microservices architecture serving 1M+ requests/day</w:t></w:r></w:p>
    <w:p><w:r><w:t>Reduced API response time by 40% through optimization</w:t></w:r></w:p>
    <w:p><w:r><w:t>Full Stack Engineer at StartupXYZ (2019-2021)</w:t></w:r></w:p>
    <w:p><w:r><w:t>Built customer dashboard using React and Node.js</w:t></w:r></w:p>
    <w:p><w:r><w:t>PROJECTS</w:t></w:r></w:p>
    <w:p><w:r><w:t>E-Commerce Platform - Handling 100k daily orders</w:t></w:r></w:p>
    <w:p><w:r><w:t>Real-Time Chat App - Supporting 50k concurrent users</w:t></w:r></w:p>
    <w:p><w:r><w:t>Data Analytics Dashboard - Processing 1B+ daily events</w:t></w:r></w:p>
    <w:p><w:r><w:t>EDUCATION</w:t></w:r></w:p>
    <w:p><w:r><w:t>B.S. Computer Science - University of Technology (2018)</w:t></w:r></w:p>
  </w:body>
</w:document>
'''

rels_xml = '''<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
</Relationships>
'''

content_types_xml = '''<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>
'''

with zipfile.ZipFile(docx_path, 'w') as docx:
    docx.writestr('[Content_Types].xml', content_types_xml)
    docx.writestr('_rels/.rels', rels_xml)
    docx.writestr('word/document.xml', document_xml)

print(f"Created DOCX file: {docx_path}")
