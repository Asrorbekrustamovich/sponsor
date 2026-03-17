import os, glob

base_dir = r"c:\Users\Asror\OneDrive\Рабочий стол\talabalarni moddiy quvvatlash\main\templates"
html_files = glob.glob(os.path.join(base_dir, '**/*.html'), recursive=True)

for file in html_files:
    if 'base.html' in file or 'sidebar.html' in file:
        continue
    with open(file, 'r', encoding='utf-8') as f:
        content = f.read()

    original_content = content

    # Reverse variable replacements
    content = content.replace('var(--primary)', '#6366f1')
    content = content.replace('var(--secondary)', '#764ba2') # Only issue might be #667eea, let's fix that next
    content = content.replace('var(--success)', '#10b981')
    content = content.replace('var(--warning)', '#f59e0b')
    content = content.replace('var(--danger)', '#ef4444')
    content = content.replace('var(--text-primary)', '#0f172a')
    content = content.replace('var(--text-secondary)', '#64748b')
    content = content.replace('var(--text-muted)', '#94a3b8')
    content = content.replace('var(--border)', '#e2e8f0')
    content = content.replace('var(--background)', '#f8fafc')
    
    # Shadows
    content = content.replace('var(--shadow-md)', '0 4px 6px rgba(0,0,0,0.1)')
    content = content.replace('var(--shadow-lg)', '0 10px 15px rgba(0,0,0,0.1)')

    # Linear gradients had 667eea before 764ba2
    content = content.replace('linear-gradient(135deg, #6366f1 0%, #764ba2 100%)', 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)')
    content = content.replace('linear-gradient(90deg, #6366f1 0%, #764ba2 100%)', 'linear-gradient(90deg, #667eea 0%, #764ba2 100%)')

    if '<style>' in content and '* {' not in content:
        content = content.replace('<style>', '<style>\n    :root {\n        --primary: #6366f1;\n        --primary-dark: #4f46e5;\n        --success: #10b981;\n        --success-light: #d1fae5;\n        --warning: #f59e0b;\n        --warning-light: #fef3c7;\n        --danger: #ef4444;\n        --danger-light: #fee2e2;\n        --surface: #ffffff;\n        --surface-hover: #f8fafc;\n        --text-primary: #0f172a;\n        --text-secondary: #64748b;\n        --text-muted: #94a3b8;\n        --border: #e2e8f0;\n        --gradient-1: linear-gradient(135deg, #667eea 0%, #764ba2 100%);\n    }\n    * {\n        margin: 0;\n        padding: 0;\n        box-sizing: border-box;\n    }\n    body {\n        font-family: \'DM Sans\', -apple-system, BlinkMacSystemFont, sans-serif;\n        background: #f8fafc;\n        color: #0f172a;\n        line-height: 1.6;\n        min-height: 100vh;\n    }')

    if content != original_content:
        with open(file, 'w', encoding='utf-8') as f:
            f.write(content)

print("Reverted template styling modifications.")
