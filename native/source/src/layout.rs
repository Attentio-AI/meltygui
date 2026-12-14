//! Layout facts for one function definition. Spans are UTF-8 bytes in the supplied
//! text, half open. Reuse Source's lexer, including its handling of comments,
//! continuations and string fields. Nothing here runs or binds application code.
use crate::scan::{NAME, NOTE, NUMBER, STRING};
use crate::store::chunks;

type Names = Vec<String>;
type Argument = (String, usize, usize);
type Call = (usize, usize, usize, String, Vec<Argument>, Names);
type Read = (usize, usize, String, usize, Names);
type Element = (usize, usize, Names);
type Statement = (
    usize,
    usize,
    usize,
    String,
    usize,
    Names,
    bool,
    Names,
    Option<Element>,
);
pub type Facts = (usize, Vec<Statement>, Vec<Call>, Vec<Read>, bool);

struct Token<'a> {
    word: &'a str,
    kind: u8,
    lo: usize,
    hi: usize,
    line: usize,
    indent: usize,
    depth: usize,
    close: usize,
}

fn tokens(text: &str) -> Option<Vec<Token<'_>>> {
    let mut result: Vec<Token<'_>> = Vec::new();
    let mut stack: Vec<usize> = vec![];
    let (mut offset, mut line, mut state) = (0, 0, 0);
    for chunk in chunks(text) {
        let strings = chunk.strings(state);
        for t in &strings.toks {
            if t.kind == NOTE {
                continue;
            }
            let lo = offset + t.start as usize;
            let hi = lo + t.len as usize;
            let word = text.get(lo..hi)?;
            if matches!(word, ")" | "]" | "}") {
                let open = stack.pop()?;
                result[open].close = result.len();
            }
            result.push(Token {
                word,
                kind: t.kind,
                lo,
                hi,
                line: line + t.line as usize,
                indent: chunk.scan().lines[t.line as usize].indent as usize,
                depth: stack.len(),
                close: 0,
            });
            if matches!(word, "(" | "[" | "{") {
                stack.push(result.len() - 1);
            }
        }
        state = strings.exit;
        offset += chunk.text.len();
        line += chunk.breaks as usize;
    }
    (stack.is_empty() && state == 0).then_some(result)
}

fn arguments(t: &[Token], open: usize) -> Vec<Argument> {
    let close = t[open].close;
    let mut args = vec![];
    let mut first = open + 1;
    for i in first..=close {
        if i != close && !(t[i].depth == t[open].depth + 1 && t[i].word == ",") {
            continue;
        }
        if first < i {
            let mut name = "";
            if first + 2 < i && t[first].kind == NAME && t[first + 1].word == "=" {
                name = t[first].word;
                first += 2;
            }
            args.push((name.into(), t[first].lo, t[i - 1].hi));
        }
        first = i + 1;
    }
    args
}

fn loop_names(t: &[Token], start: usize, end: usize) -> Names {
    t[start..end]
        .iter()
        .take_while(|w| w.word != "in")
        .filter(|w| w.kind == NAME)
        .map(|w| w.word.to_owned())
        .collect()
}

pub fn read(text: &str, partial: bool) -> Option<Facts> {
    let t = tokens(text)?;
    let def = t.iter().position(|w| w.depth == 0 && w.word == "def")?;
    let colon = def
        + t[def..]
            .iter()
            .position(|w| w.depth == 0 && w.word == ":")?;
    let body = t[colon].hi;
    let (mut statements, mut calls, mut reads) = (vec![], vec![], vec![]);
    let mut loops: Vec<(usize, Names)> = vec![];
    let mut safe = true;
    let mut start = colon + 1;
    while start < t.len() {
        let head = &t[start];
        if head.line != t[colon].line && head.indent <= t[def].indent {
            return None;
        }
        let mut end = start;
        let mut assign = None;
        let mut generator = None;
        let mut opaque = false;
        while end < t.len() {
            let w = &t[end];
            if w.depth == 0 {
                if end > start
                    && w.line != t[end - 1].line
                    && t[end - 1].depth == 0
                    && t[end - 1].word != "\\"
                    && t[end - 1].close == 0
                {
                    break;
                }
                if w.word == ";" {
                    break;
                }
                if matches!(w.word, "=" | "+=" | "-=" | "*=" | "/=") {
                    if assign.is_some() {
                        if !partial {
                            return None;
                        }
                        opaque = true;
                    }
                    assign = Some(end);
                }
            }
            if partial && matches!(w.word, "lambda" | ":=" | "global" | "nonlocal") {
                opaque = true;
            } else if matches!(
                w.word,
                "def"
                    | "class"
                    | "async"
                    | "lambda"
                    | "global"
                    | "nonlocal"
                    | "yield"
                    | "while"
                    | ":="
            ) {
                return None;
            }
            if matches!(
                w.word,
                "import"
                    | "from"
                    | "del"
                    | "raise"
                    | "assert"
                    | "//"
                    | "**"
                    | "%"
                    | "<<"
                    | ">>"
                    | "|"
                    | "&"
                    | "^"
                    | "~"
                    | "@"
                    | "//="
                    | "**="
                    | "%="
                    | "&="
                    | "|="
                    | "^="
                    | ">>="
                    | "<<="
                    | "@="
            ) {
                safe = false;
            }
            if w.word == "for" && w.depth > 0 {
                let open = (start..end).rev().find(|&i| t[i].close > end)?;
                if generator.is_some() || t[open].word != "(" {
                    if !partial {
                        return None;
                    }
                    opaque = true;
                } else {
                    generator = Some((open, end));
                }
            }
            end += 1;
            if w.word == ":" && w.depth == 0 && matches!(head.word, "if" | "elif" | "else" | "for")
            {
                break;
            }
        }
        if start == end {
            start += 1;
            continue;
        }
        let indent = head.indent
            + usize::from(
                start > colon + 1 && t[start - 1].word == ":" && t[start - 1].line == head.line,
            );
        while loops.last().is_some_and(|(level, _)| *level >= indent) {
            loops.pop();
        }
        let outer = loops
            .last()
            .map(|(_, names)| names.clone())
            .unwrap_or_default();
        // A partial plan observes only local geometry. Keep the statement as
        // a barrier without binding its comprehension or walking its calls.
        if opaque {
            safe = false;
            statements.push((
                indent,
                head.lo,
                t[end - 1].hi,
                "opaque".into(),
                head.lo,
                vec![],
                false,
                outer,
                None,
            ));
            start = end;
            continue;
        }
        let generated =
            generator.map(|(open, at)| (t[open + 1].lo, t[at - 1].hi, loop_names(&t, at + 1, end)));
        let mut rhs = start;
        let mut names = vec![];
        let mut kind = head.word;
        if let Some(at) = assign {
            kind = t[at].word;
            rhs = at + 1;
            if rhs == end {
                return None;
            }
            for w in &t[start..at] {
                if w.word == ":" {
                    break;
                }
                if matches!(w.word, "." | "[") {
                    safe = false;
                }
                if w.kind == NAME {
                    names.push(w.word.to_owned());
                }
            }
        } else if head.word == "for" {
            names = loop_names(&t, start + 1, end);
            loops.push((indent, names.clone()));
        }
        let literal = rhs + 1 == end && t[rhs].kind == NUMBER;
        statements.push((
            indent,
            head.lo,
            t[end - 1].hi,
            kind.to_owned(),
            t[rhs].lo,
            names,
            literal,
            outer.clone(),
            generated.clone(),
        ));
        let mut i = rhs;
        while i < end {
            // A comprehension's target binds names. Only its element and iterable read them.
            if t[i].word == "for" {
                while i < end && t[i].word != "in" {
                    if matches!(t[i].word, "." | "[") {
                        safe = false;
                    }
                    i += 1;
                }
                continue;
            }
            if t[i].kind != NAME {
                i += 1;
                continue;
            }
            let scope = match generator {
                Some((open, at)) if open < i && i < at => generated.as_ref()?.2.clone(),
                _ => outer.clone(),
            };
            let first = i;
            let mut split = 0;
            let mut name = t[i].word.to_owned();
            while i + 2 < end && t[i + 1].word == "." && t[i + 2].kind == NAME {
                split = t[i + 1].lo;
                i += 2;
                name.push('.');
                name.push_str(t[i].word);
            }
            let lo = t[first].lo;
            let next = i + 1;
            if next < end && t[next].word == "(" {
                let args = arguments(&t, next);
                if matches!(name.as_str(), "min" | "max")
                    && (args.len() != 2 || args.iter().any(|a| !a.0.is_empty()))
                {
                    safe = false;
                }
                calls.push((
                    lo,
                    t[i].hi,
                    t[t[next].close].hi,
                    name.clone(),
                    args,
                    scope.clone(),
                ));
                split = 0;
            } else {
                while i + 3 < end
                    && t[i + 1].word == "["
                    && t[i + 2].kind == STRING
                    && t[i + 3].word == "]"
                {
                    split = t[i + 1].lo;
                    i += 3;
                    name = text[lo..t[i].hi].to_owned();
                }
            }
            if (first == start || t[first - 1].word != ".") && (next >= end || t[next].word != "=")
            {
                reads.push((lo, t[i].hi, name, split, scope));
            }
            i += 1;
        }
        start = end;
    }
    Some((body, statements, calls, reads, safe))
}
