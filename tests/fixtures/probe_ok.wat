(module
  (memory 1)
  (memory 1)
  (memory 1)
  (export "memory" (memory 0))
  (export "_start" (func 0))
  (func (local i32 i32 i32)
    i32.const 0
    local.set 0
    loop
      i32.const 32
      local.set 1
      local.get 1
      local.get 1
      i32.load 2 offset=28 align=1
      i32.const 1
      i32.add
      i32.store 2 offset=28 align=1
      i32.const 64
      local.set 1
      local.get 1
      i32.const 1
      i32.store 2 offset=28 align=1
      i32.const 96
      local.set 2
      local.get 2
      local.get 2
      i32.load 2 offset=28 align=1
      i32.const 2
      i32.add
      i32.store 2 offset=28 align=1
      i32.const 0
      i32.const 0
      i32.load
      local.get 0
      i32.add
      i32.store
      local.get 0
      i32.const 1
      i32.add
      local.tee 0
      i32.const 10
      i32.lt_u
      br_if 0
    end
  )
)
