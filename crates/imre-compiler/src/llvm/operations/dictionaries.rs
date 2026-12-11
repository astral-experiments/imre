use super::Emitter;
use crate::ir::{DictEntry, Type};
use crate::llvm::{Value, representation_kind};

impl Emitter<'_, '_> {
    pub(super) fn dictionary(&mut self, ty: Type, entries: &[DictEntry]) -> Value {
        let (key, item) = self
            .module
            .types
            .mapping(ty)
            .expect("checked dictionary layout");
        let value = Value {
            ty,
            operand: self.instruction(format!(
                "call ptr @imre_dict_new(i32 {}, i32 {})",
                representation_kind(key, &self.module.types),
                representation_kind(item, &self.module.types),
            )),
            small_integer: false,
        };
        let dict = self.owned(value);
        for entry in entries {
            let key = self.operand(entry.key.as_ref().expect("explicit dictionary entry"));
            let value = self.operand(&entry.value);
            self.set_item(&dict, &key.value, &value.value, false);
            self.release_operand(&value);
            self.release_operand(&key);
        }
        dict
    }
}
