"""Pure markup and CSS transforms for the stack exporters.

No file I/O and no Qt: every function maps HTML/CSS strings to HTML/CSS/JSX/
Pug strings, so each transform is unit-testable on its own.
"""
import html
import json
import re
from html.parser import HTMLParser

VOID_TAGS = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link',
             'meta', 'param', 'source', 'track', 'wbr'}
JSX_TAGS = {'textpath': 'textPath'}
JSX_ATTRS = {
    'class': 'className', 'for': 'htmlFor', 'tabindex': 'tabIndex',
    'viewbox': 'viewBox', 'preserveaspectratio': 'preserveAspectRatio',
    'stroke-width': 'strokeWidth', 'stroke-linecap': 'strokeLinecap',
    'stroke-linejoin': 'strokeLinejoin', 'stroke-dasharray': 'strokeDasharray',
    'vector-effect': 'vectorEffect', 'text-anchor': 'textAnchor',
    'xml:space': 'xmlSpace', 'startoffset': 'startOffset',
    'playsinline': 'playsInline', 'readonly': 'readOnly',
    'maxlength': 'maxLength', 'colspan': 'colSpan', 'rowspan': 'rowSpan',
    'contenteditable': 'contentEditable', 'autocomplete': 'autoComplete',
    'crossorigin': 'crossOrigin', 'srcset': 'srcSet',
}


# --------------------------------------------------------------------------
# Naming helpers
# --------------------------------------------------------------------------

def slugify(value, fallback='page'):
    slug = re.sub(r'[^a-z0-9]+', '-', str(value or '').lower()).strip('-')[:48].strip('-')
    return slug or fallback


def component_name(value, fallback='Page'):
    words = re.findall(r'[A-Za-z0-9]+', str(value or ''))
    name = ''.join(w[:1].upper() + w[1:] for w in words)
    if not name:
        name = fallback
    if name[0].isdigit():
        name = fallback + name
    return name


def unique_list(values, separator='-'):
    """Return a list of unique values in input order, appending 2, 3 … on collisions."""
    seen, result = set(), []
    for value in values:
        base = value
        n = 2
        while value in seen:
            value = f'{base}{separator}{n}'
            n += 1
        seen.add(value)
        result.append(value)
    return result


# --------------------------------------------------------------------------
# HTML fragment rewriting (standard library only)
# --------------------------------------------------------------------------

def esc_text(data):
    return (data.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
                .replace('{', '&#123;').replace('}', '&#125;'))


def esc_attr(value):
    return html.escape(value, quote=True)


def camel_style_name(name):
    bits = name.split('-')
    if bits and bits[0] == '':
        bits = bits[1:]
        first = bits[0].capitalize() if bits else ''
    else:
        first = bits[0] if bits else ''
    return first + ''.join(part.capitalize() for part in bits[1:])


def style_object(value):
    """Turn a CSS declaration list into a JS object literal (React style prop)."""
    pairs = []
    for part in value.split(';'):
        part = part.strip()
        if ':' not in part:
            continue
        key, val = part.split(':', 1)
        key, val = key.strip(), val.strip()
        if not key:
            continue
        jsx_key = key if key.startswith('--') else camel_style_name(key)
        pairs.append(f'{json.dumps(jsx_key)}: {json.dumps(val)}')
    return '{' + ', '.join(pairs) + '}'


class _Rewriter(HTMLParser):
    """Parse a markup fragment and re-serialize it for a template language."""

    def __init__(self, mode='html', brace_attrs=False):
        super().__init__(convert_charrefs=True)
        self.out = []
        self.mode = mode  # 'html' | 'jsx'
        self.brace_attrs = brace_attrs

    def _open(self, tag, attrs, self_closing):
        name = JSX_TAGS.get(tag, tag) if self.mode == 'jsx' else tag
        rendered = []
        for raw, value in attrs:
            if self.mode == 'jsx':
                key = JSX_ATTRS.get(raw, raw)
                if value is None:
                    rendered.append(f'{key}={{true}}')
                elif raw == 'style':
                    rendered.append(f'style={{{style_object(value)}}}')
                else:
                    rendered.append(f'{key}="{esc_attr(value)}"')
            elif value is None:
                rendered.append(raw)
            else:
                rendered.append(f'{raw}="{self._template_attr(value)}"')
        inner = (' ' + ' '.join(rendered)) if rendered else ''
        if self.mode == 'jsx' and (tag in VOID_TAGS or self_closing):
            return f'<{name}{inner} />'
        return f'<{name}{inner}>'

    def _template_attr(self, value):
        escaped = esc_attr(value)
        return escaped.replace('{', '&#123;').replace('}', '&#125;') if self.brace_attrs else escaped

    def handle_starttag(self, tag, attrs):
        self.out.append(self._open(tag, attrs, False))

    def handle_startendtag(self, tag, attrs):
        self.out.append(self._open(tag, attrs, True))

    def handle_endtag(self, tag):
        if self.mode == 'jsx' and tag in VOID_TAGS:
            return
        self.out.append(f'</{JSX_TAGS.get(tag, tag) if self.mode == "jsx" else tag}>')

    def handle_data(self, data):
        if self.mode == 'jsx':
            if '\n' in data:
                self.out.append('{' + json.dumps(data) + '}')
            else:
                self.out.append(esc_text(data))
        else:
            self.out.append(esc_text(data))

    def handle_comment(self, data):
        if self.mode == 'jsx':
            self.out.append('{/* ' + data.replace('*/', '* /') + ' */}')
        else:
            self.out.append('<!--' + data.replace('--', '- -') + '-->')


def to_jsx(markup):
    rewriter = _Rewriter('jsx')
    rewriter.feed(markup)
    rewriter.close()
    return ''.join(rewriter.out)


def brace_safe(markup, attrs=False):
    """Escape braces so Vue/Svelte templates keep them literal."""
    rewriter = _Rewriter('html', brace_attrs=attrs)
    rewriter.feed(markup)
    rewriter.close()
    return ''.join(rewriter.out)


# --------------------------------------------------------------------------
# Pug syntax emission (indentation-based template language)
# --------------------------------------------------------------------------

class _PugWriter(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lines = []
        self.depth = 1  # page bodies are emitted inside a `block content`

    def _line(self, text):
        self.lines.append('  ' * self.depth + text)

    @staticmethod
    def _tag_line(tag, attrs):
        ident, classes, rest = '', [], []
        for raw, value in attrs:
            if raw == 'id' and value:
                ident = '#' + re.sub(r'[^A-Za-z0-9_-]', '', value)
            elif raw == 'class' and value:
                classes += ['.' + re.sub(r'[^A-Za-z0-9_-]', '', c) for c in value.split() if c]
            elif value is None:
                rest.append(raw)
            else:
                rest.append(f'{raw}="{str(value).replace(chr(34), chr(39))}"')
        attrs_out = '(' + ', '.join(rest) + ')' if rest else ''
        return f'{tag}{ident}{"".join(classes)}{attrs_out}'

    def handle_starttag(self, tag, attrs):
        self._line(self._tag_line(tag, attrs))
        if tag not in VOID_TAGS:
            self.depth += 1

    def handle_startendtag(self, tag, attrs):
        self._line(self._tag_line(tag, attrs))

    def handle_endtag(self, tag):
        if tag not in VOID_TAGS:
            self.depth = max(0, self.depth - 1)

    def handle_data(self, data):
        for line in data.splitlines():
            if line.strip():
                self._line('| ' + ' '.join(line.split()))

    def handle_comment(self, data):
        self._line('// ' + ' '.join(data.split()))


def to_pug(markup, depth=1):
    writer = _PugWriter()
    writer.depth = depth
    writer.feed(markup)
    writer.close()
    return '\n'.join(writer.lines)


# --------------------------------------------------------------------------
# Style emission rules: utility classes, CSS variables, fluid clamp math
# --------------------------------------------------------------------------

def _num(value):
    """Trim a px number: '47.25000000px' -> '47.25px'."""
    match = re.fullmatch(r'(-?\d+(?:\.\d+)?)(px|)', str(value).strip())
    if not match:
        return None
    number = f'{float(match.group(1)):.4f}'.rstrip('0').rstrip('.')
    return number + (match.group(2) or 'px')


UTILITY_SPACING = {'left': 'left', 'top': 'top', 'width': 'w', 'height': 'h',
                   'padding': 'p', 'margin': 'm', 'gap': 'gap'}


def decl_to_utility(prop, value):
    """Map one CSS declaration to a Tailwind-style arbitrary-value utility."""
    value = value.strip()
    if prop in UTILITY_SPACING:
        n = _num(value)
        return f'{UTILITY_SPACING[prop]}-[{n}]' if n else ''
    if prop == 'font-size':
        n = _num(value)
        return f'text-[{n}]' if n else ''
    if prop == 'font-weight':
        return f'font-[{int(float(value))}]' if re.fullmatch(r'\d+', value) else ''
    if prop == 'line-height':
        return f'leading-[{value}]' if re.fullmatch(r'[\d.]+', value) else ''
    if prop == 'letter-spacing':
        n = _num(value)
        return f'tracking-[{n}]' if n else ''
    if prop == 'text-align' and value in ('left', 'center', 'right', 'justify'):
        return f'text-{value}'
    if prop == 'font-style' and value == 'italic':
        return 'italic'
    if prop == 'text-transform' and value in ('uppercase', 'lowercase'):
        return value
    if prop == 'border-radius':
        n = _num(value)
        return f'rounded-[{n}]' if n else ''
    if prop == 'border':
        match = re.fullmatch(r'(\d+(?:\.\d+)?px)\s+solid\s+(#\w+)', value)
        if match:
            return f'border-[{match.group(1)}] border-solid border-[{match.group(2)}]'
        return ''
    if prop == 'color' and re.fullmatch(r'#[0-9a-fA-F]{3,8}', value):
        return f'text-[{value.lower()}]'
    if prop == 'background' and re.fullmatch(r'#[0-9a-fA-F]{3,8}', value):
        return f'bg-[{value.lower()}]'
    return ''


class _UtilitiesPass(HTMLParser):
    """Replace item-level inline styles with utility classes (tokens layout math)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = []

    def _emit(self, tag, attrs, self_closing):
        classes, style_residual, rendered = [], [], []
        for raw, value in attrs:
            if raw == 'class' and value:
                classes.append(value)
            elif raw == 'style' and value:
                for decl in value.split(';'):
                    decl = decl.strip()
                    if ':' not in decl:
                        continue
                    prop, val = decl.split(':', 1)
                    utility = decl_to_utility(prop.strip().lower(), val)
                    if utility:
                        classes.append(utility)
                    else:
                        style_residual.append(f'{prop.strip()}:{val.strip()}')
            elif value is None:
                rendered.append(raw)
            else:
                rendered.append(f'{raw}="{esc_attr(value)}"')
        if classes:
            rendered.insert(0, 'class="' + esc_attr(' '.join(c for c in classes if c)) + '"')
        if style_residual:
            rendered.append('style="' + esc_attr(';'.join(style_residual)) + '"')
        inner = (' ' + ' '.join(rendered)) if rendered else ''
        if tag in VOID_TAGS or self_closing:
            self.out.append(f'<{tag}{inner} />')
        else:
            self.out.append(f'<{tag}{inner}>')

    def handle_starttag(self, tag, attrs):
        self._emit(tag, attrs, False)

    def handle_startendtag(self, tag, attrs):
        self._emit(tag, attrs, True)

    def handle_endtag(self, tag):
        if tag not in VOID_TAGS:
            self.out.append(f'</{tag}>')

    def handle_data(self, data):
        self.out.append(esc_text(data))

    def handle_comment(self, data):
        self.out.append('<!--' + data.replace('--', '- -') + '-->')


def utilities_pass(body):
    """Emission rule for utility-CSS stacks: classes instead of inline styles."""
    writer = _UtilitiesPass()
    writer.feed(body)
    writer.close()
    return ''.join(writer.out)


TOKEN_ORDER = 8


def token_block(ir):
    """:root custom properties for the design tokens (variables style rule)."""
    lines = [':root {']
    for i, color in enumerate(ir['tokens']['colors'][:TOKEN_ORDER], 1):
        lines.append(f'  --color-{i}: {color};')
    for i, font in enumerate(ir['tokens']['fonts'][:4], 1):
        lines.append(f'  --font-{i}: {font};')
    lines.append('}\n')
    return '\n'.join(lines)


# Keyframes that describe motion rather than page layout. They are identical
# for every page, so they belong in the shared stylesheet.
MOTION_KEYFRAMES = ('object-motion', 'preset-fade', 'preset-slide',
                    'preset-pulse', 'kit-spin', 'editorial-enter')


def _find_rule(css, prefix):
    """Return ``(start, end)`` of the braced rule starting at ``prefix``."""
    start = css.find(prefix)
    if start < 0:
        return None
    brace = css.find('{', start)
    if brace < 0:
        return None
    depth = 0
    for i in range(brace, len(css)):
        if css[i] == '{':
            depth += 1
        elif css[i] == '}':
            depth -= 1
            if depth == 0:
                return (start, i + 1)
    return None


def extract_rule(css, prefix):
    span = _find_rule(css, prefix)
    return css[span[0]:span[1]] if span else ''


def strip_rules(css, prefixes):
    """Remove the given braced rules from a stylesheet."""
    out = css
    for prefix in prefixes:
        while True:
            span = _find_rule(out, prefix)
            if not span:
                break
            out = out[:span[0]] + out[span[1]:]
    return out


def shared_token_motion_css(ir, samples=()):
    """The page-independent stylesheet: design tokens + motion keyframes."""
    parts = [token_block(ir).rstrip()]
    seen = set()
    for css in samples:
        for name in MOTION_KEYFRAMES:
            if name in seen:
                continue
            rule = extract_rule(css, f'@keyframes {name}')
            if rule:
                seen.add(name)
                parts.append(rule)
    return '\n\n'.join(parts) + '\n'


def page_scoped_css(css, ir):
    """Page stylesheet with the shared token/motion rules removed."""
    tokens = token_block(ir).rstrip()
    if tokens and tokens in css:
        css = css.replace(tokens, '', 1)
    return strip_rules(css, [f'@keyframes {n}' for n in MOTION_KEYFRAMES]).lstrip()


def fluid_css(css):
    """Fluid clamp/scale formulas for the typography found in a stylesheet."""
    def clamp_font(match):
        size = float(match.group(1))
        return ('font-size:clamp(%.0fpx, %.2fvw, %.0fpx)'
                % (size * 0.75, size / 14.4, size * 1.25))
    return re.sub(r'font-size:(\d+(?:\.\d+)?)px', clamp_font, css)


def fluid_body(body):
    """Fluid clamp/scale formulas for inline typography."""
    def clamp_font(match):
        size = float(match.group(1))
        return ('font-size:clamp(%.0fpx, %.2fvw, %.0fpx)'
                % (size * 0.75, size / 14.4, size * 1.25))
    return re.sub(r'font-size:(\d+(?:\.\d+)?)px', clamp_font, body)


# --------------------------------------------------------------------------
# CSS scoping for the component families
# --------------------------------------------------------------------------

def split_top_level(text, delimiter):
    parts, depth, quote, start = [], 0, '', 0
    for i, ch in enumerate(text):
        if quote:
            if ch == quote:
                quote = ''
            continue
        if ch in '"\'':
            quote = ch
        elif ch in '([':
            depth += 1
        elif ch in ')]':
            depth = max(0, depth - 1)
        elif ch == delimiter and depth == 0:
            parts.append(text[start:i])
            start = i + 1
    parts.append(text[start:])
    return parts


def _scope_block(css, prefix):
    """Prefix every selector in one CSS nesting level with ``prefix``."""
    out, i, n = [], 0, len(css)
    while i < n:
        j = i
        while j < n and css[j] not in '{;':
            j += 1
        if j >= n:
            out.append(css[i:])
            break
        if css[j] == ';':
            out.append(css[i:j + 1])
            i = j + 1
            continue
        prelude = css[i:j].strip()
        depth, k = 1, j + 1
        while k < n and depth:
            if css[k] == '{':
                depth += 1
            elif css[k] == '}':
                depth -= 1
            k += 1
        inner = css[j + 1:k - 1]
        if prelude.startswith('@'):
            at_match = re.match(r'@[\w-]+', prelude)
            at = at_match.group(0).lower() if at_match else ''
            if at in ('@media', '@supports', '@container', '@layer', '@starting-style'):
                out.append(prelude + ' {' + _scope_block(inner, prefix) + '}')
            else:  # @keyframes, @font-face, @page: leave untouched
                out.append(prelude + ' {' + inner + '}')
        elif not prelude:
            out.append('{' + inner + '}')
        else:
            selectors = []
            for selector in split_top_level(prelude, ','):
                stripped = selector.strip()
                if not stripped:
                    continue
                if stripped.startswith(('html', 'body', ':root')):
                    selectors.append(stripped)
                else:
                    selectors.append(prefix + stripped)
            out.append(', '.join(selectors) + ' {' + inner + '}')
        i = k
    return ''.join(out)


def scope_css(css, scope_class):
    """Scope a page's stylesheet under a wrapper class so pages can share one document."""
    return _scope_block(css, f'.{scope_class} ')


# --------------------------------------------------------------------------
# Splitting a rendered page document into HTML / CSS / JS parts
# --------------------------------------------------------------------------

def split_document(doc):
    """Return {'head', 'css', 'body', 'scripts'} for a rendered page document."""
    style_open, style_close = doc.find('<style>'), doc.find('</style>')
    if style_open < 0 or style_close < 0:
        raise ValueError('Exported page is missing its style block')
    head = doc[:style_open]
    css = doc[style_open + len('<style>'):style_close]
    rest = doc[style_close + len('</style>'):]
    body_end = rest.find('<script>')
    if body_end < 0:
        raise ValueError('Exported page is missing its script blocks')
    body = rest[:body_end].strip()
    scripts = re.findall(r'<script>(.*?)</script>', rest[body_end:], re.S)
    return {'head': head, 'css': css.strip('\n'), 'body': body, 'scripts': scripts}


# --------------------------------------------------------------------------
# Per-family page emitters
# --------------------------------------------------------------------------
