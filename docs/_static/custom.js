// Custom JavaScript for AMR System documentation

document.addEventListener('DOMContentLoaded', function() {
    // Add copy buttons to all code blocks
    const codeBlocks = document.querySelectorAll('pre');
    codeBlocks.forEach((block) => {
        // Create copy button
        const copyButton = document.createElement('button');
        copyButton.className = 'copy-button';
        copyButton.textContent = 'Copy';
        copyButton.style.cssText = `
            position: absolute;
            right: 5px;
            top: 5px;
            padding: 3px 8px;
            background: #2980b9;
            color: white;
            border: none;
            border-radius: 3px;
            cursor: pointer;
            font-size: 12px;
        `;
        
        // Position relative for absolute positioning
        block.style.position = 'relative';
        block.appendChild(copyButton);
        
        // Copy functionality
        copyButton.addEventListener('click', () => {
            const code = block.querySelector('code').innerText;
            navigator.clipboard.writeText(code).then(() => {
                copyButton.textContent = 'Copied!';
                setTimeout(() => {
                    copyButton.textContent = 'Copy';
                }, 2000);
            });
        });
    });
    
    // Add GitHub stars button
    const header = document.querySelector('.wy-side-nav-search');
    if (header) {
        const githubBtn = document.createElement('a');
        githubBtn.className = 'github-button';
        githubBtn.href = 'https://github.com/yourusername/amr-bubble-sheet';
        githubBtn.setAttribute('data-icon', 'octicon-star');
        githubBtn.setAttribute('data-size', 'large');
        githubBtn.setAttribute('data-show-count', 'true');
        githubBtn.setAttribute('aria-label', 'Star yourusername/amr-bubble-sheet on GitHub');
        githubBtn.textContent = 'Star on GitHub';
        githubBtn.style.cssText = `
            display: block;
            margin-top: 10px;
            padding: 8px;
            background: #24292e;
            color: white;
            text-align: center;
            border-radius: 4px;
            text-decoration: none;
        `;
        header.appendChild(githubBtn);
    }
    
    // Smooth scrolling for anchor links
    document.querySelectorAll('a[href^="#"]').forEach(anchor => {
        anchor.addEventListener('click', function(e) {
            e.preventDefault();
            const targetId = this.getAttribute('href');
            if (targetId === '#') return;
            
            const targetElement = document.querySelector(targetId);
            if (targetElement) {
                window.scrollTo({
                    top: targetElement.offsetTop - 20,
                    behavior: 'smooth'
                });
            }
        });
    });
    
    // Add table of contents to long pages
    const longArticles = document.querySelectorAll('.wy-nav-content');
    longArticles.forEach(article => {
        const headings = article.querySelectorAll('h2, h3');
        if (headings.length > 3) {
            const toc = document.createElement('div');
            toc.className = 'table-of-contents';
            toc.innerHTML = '<h3>On this page</h3><ul></ul>';
            
            headings.forEach(heading => {
                if (heading.id) {
                    const li = document.createElement('li');
                    const a = document.createElement('a');
                    a.href = `#${heading.id}`;
                    a.textContent = heading.textContent;
                    a.style.marginLeft = (heading.tagName === 'H3' ? '15px' : '0');
                    li.appendChild(a);
                    toc.querySelector('ul').appendChild(li);
                }
            });
            
            article.insertBefore(toc, article.firstChild);
        }
    });
});
