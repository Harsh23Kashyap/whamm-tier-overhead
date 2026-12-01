(module
  (memory 1)
  (memory 1)
  (export "memory" (memory 0))
  (export "_start" (func 0))
  (func (local i32 i32)
    i32.const 0
    local.set 0
    loop
      i32.const 0
      local.set 1
      local.get 1
      local.get 1
      i32.load 1 offset=28 align=1
      i32.const 1
      i32.add
      i32.store 1 offset=28 align=1
      local.get 0
      i32.const 3
      i32.rem_u
      if
        i32.const 64
        local.set 1
        local.get 1
        local.get 1
        i32.load 1 offset=28 align=1
        i32.const 1
        i32.add
        i32.store 1 offset=28 align=1
      end
      i32.const 32
      local.set 1
      local.get 1
      local.get 1
      i32.load 1 offset=28 align=1
      i32.const 1
      i32.add
      i32.store 1 offset=28 align=1
      local.get 0
      i32.const 1
      i32.add
      local.tee 0
      i32.const 7
      i32.lt_u
      br_if 0
    end
  )
)
