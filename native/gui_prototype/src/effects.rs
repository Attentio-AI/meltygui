//! Fragment programs and per-fill parameters owned by one GL texture cache.
use super::*;

extern "C" {
    fn glUniform4fv(location: i32, count: i32, values: *const f32);
    fn glCopyTexSubImage2D(target: u32, level: i32, xoffset: i32, yoffset: i32,
                           x: i32, y: i32, width: i32, height: i32);
    fn glGenerateMipmap(target: u32);
}

struct Program {
    id: u32,
    viewport: i32,
    packed: i32,
    wide: i32,
    hdr: i32,
    size: i32,
    corners: i32,
    values: i32,
    time: i32,
    mouse: i32,
    backdrop: i32,
}

impl Program {
    unsafe fn compile(source: &str) -> PyResult<Self> {
        if source.contains('\0') {
            return Err(PyRuntimeError::new_err("NUL in effect source"));
        }
        let fragment = shader(0x8B30, source)?;
        let vertex = shader(0x8B31, &VERTEX.replace("size", "viewport"))?;
        let id = glCreateProgram();
        glAttachShader(id, vertex);
        glAttachShader(id, fragment);
        glLinkProgram(id);
        glDeleteShader(vertex);
        glDeleteShader(fragment);
        let mut linked = 0;
        glGetProgramiv(id, 0x8B82, &mut linked);
        if linked == 0 {
            let mut log = [0i8; 4096];
            glGetProgramInfoLog(id, 4096, ptr::null_mut(), log.as_mut_ptr());
            glDeleteProgram(id);
            return Err(PyRuntimeError::new_err(std::ffi::CStr::from_ptr(log.as_ptr()).to_string_lossy().into_owned()));
        }
        let loc = |name: &[u8]| glGetUniformLocation(id, name.as_ptr().cast());
        Ok(Self { id, viewport: loc(b"viewport\0"), packed: loc(b"melty\0"), wide: loc(b"wide\0"),
                  hdr: loc(b"hdr\0"), size: loc(b"size\0"), corners: loc(b"corners\0"),
                  values: loc(b"values\0"), time: loc(b"time\0"), mouse: loc(b"mouse\0"),
                  backdrop: loc(b"backdrop\0") })
    }
}

struct Row {
    program: u32,
    size: (f32, f32),
    corners: [f32; 4],
    values: Vec<[f32; 4]>,
    time: f32,
    mouse: (f32, f32),
}

#[derive(Default)]
pub(super) struct Effects {
    programs: HashMap<u32, Program>,
    rows: HashMap<u32, Row>,
    backdrop: u32,
    dimensions: (i32, i32),
}

impl Effects {
    pub(super) fn compile(&mut self, source: &str) -> PyResult<(u32, bool, bool)> {
        let program = unsafe {Program::compile(source)?};
        let id = program.id;
        let uniforms = (id, program.time >= 0, program.mouse >= 0);
        self.programs.insert(id, program);
        Ok(uniforms)
    }

    pub(super) fn create(&mut self, program: u32, size: (f32, f32), corners: [f32; 4]) -> PyResult<u32> {
        if !self.programs.contains_key(&program) {
            return Err(PyRuntimeError::new_err("unknown effect program"));
        }
        let mut token = 0;
        unsafe { glGenTextures(1, &mut token); }
        self.rows.insert(token, Row { program, size, corners, values: vec![], time: 0., mouse: (0., 0.) });
        Ok(token)
    }

    pub(super) fn update(&mut self, token: u32, values: Vec<[f32; 4]>, time: f32, mouse: (f32, f32)) {
        if let Some(row) = self.rows.get_mut(&token) {
            row.values = values;
            row.time = time;
            row.mouse = mouse;
        }
    }

    pub(super) fn resize(&mut self, token: u32, size: (f32, f32)) {
        if let Some(row) = self.rows.get_mut(&token) { row.size = size; }
    }

    pub(super) fn forget(&mut self, token: u32) {
        if self.rows.remove(&token).is_some() {
            unsafe { glDeleteTextures(1, &token); }
        }
    }

    unsafe fn snapshot(&mut self, w: i32, h: i32) {
        if self.backdrop == 0 {
            glGenTextures(1, &mut self.backdrop);
        }
        glBindTexture(TEX, self.backdrop);
        if self.dimensions != (w, h) {
            glTexImage2D(TEX, 0, 0x881A, w, h, 0, 0x1908, 0x1406, ptr::null());
            glTexParameteri(TEX, 0x2801, 0x2703);
            glTexParameteri(TEX, 0x2800, 0x2601);
            glTexParameteri(TEX, 0x2802, 0x812F);
            glTexParameteri(TEX, 0x2803, 0x812F);
            self.dimensions = (w, h);
        }
        glCopyTexSubImage2D(TEX, 0, 0, 0, 0, 0, w, h);
        glGenerateMipmap(TEX);
    }

    pub(super) unsafe fn draw(&mut self, token: u32, count: i32, offset: usize, base: i32,
                               viewport: (i32, i32), normal: u32, packed: bool, hdr: (f32, f32),
                               wide: &[f32; 9]) -> bool {
        if self.rows.is_empty() { return false; }
        let Some(row) = self.rows.get(&token) else {return false};
        let program = &self.programs[&row.program];
        let behind = program.backdrop >= 0;
        glUseProgram(program.id);
        glUniform2f(program.viewport, viewport.0 as f32, viewport.1 as f32);
        glUniform1i(program.packed, packed as i32);
        glUniform2f(program.hdr, hdr.0, hdr.1);
        glUniformMatrix3fv(program.wide, 1, 0, wide.as_ptr());
        glUniform2f(program.size, row.size.0, row.size.1);
        glUniform4fv(program.corners, 1, row.corners.as_ptr());
        glUniform4fv(program.values, row.values.len() as i32, row.values.as_ptr().cast());
        glUniform1f(program.time, row.time);
        glUniform2f(program.mouse, row.mouse.0, row.mouse.1);
        if behind {
            self.snapshot(viewport.0, viewport.1);
        }
        glBlendFuncSeparate(1, 0x0303, 1, 0x0303);
        glDrawElementsBaseVertex(4, count, 0x1405, (offset * 4) as *const c_void, base);
        glBlendFuncSeparate(0x88F9, 0x88FA, 1, 0x0303);
        glUseProgram(normal);
        true
    }

    pub(super) unsafe fn close(&mut self) {
        for (_, program) in self.programs.drain() {
            glDeleteProgram(program.id);
        }
        for (token, _) in self.rows.drain() {
            glDeleteTextures(1, &token);
        }
        glDeleteTextures(1, &self.backdrop);
        self.backdrop = 0;
    }
}
