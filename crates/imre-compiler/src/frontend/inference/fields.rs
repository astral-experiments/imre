//! Infer storage from the checked initializer. Inherited methods are checked
//! for each receiver, but only the declaring class can choose a slot's type.
use super::*;
use crate::classes::FieldType;

type Slot = (usize, usize);

impl ClassInfo<'_> {
    fn field_owner(&self, mut class: usize, field: usize) -> usize {
        let declarations = &self.declarations.definitions;
        while let Some(parent) = declarations[class].storage_base
            && field < declarations[parent].fields.len()
        {
            class = parent;
        }
        class
    }

    pub(super) fn pending_field(&self) -> Option<Slot> {
        self.fields.iter().enumerate().find_map(|(class, fields)| {
            fields
                .iter()
                .position(|&ty| ty == Type::Unrepresented)
                .map(|field| (class, field))
        })
    }

    pub(super) fn unresolved_field(&self, graph: &SourceGraph, (class, index): Slot) -> Diagnostic {
        let class = &self.declarations.definitions[self.field_owner(class, index)];
        let field = &class.fields[index];
        graph.modules[field.module].diagnostic(
            &field.ty,
            &format!("cannot infer a fixed native type for '{}.{}'. Annotate the field or pass a concrete value to the constructor", class.name, field.name),
        ).classified(Kind::UnsupportedRepresentation)
    }
}

impl Inference {
    pub(super) fn document_field(&self, classes: &ClassInfo, class: usize, field: usize) {
        self.field_updates
            .borrow_mut()
            .insert((classes.field_owner(class, field), field), documents::MAP);
    }

    pub(super) fn apply_field_updates(
        &self,
        classes: &mut ClassInfo,
        graph: &SourceGraph,
    ) -> StdResult<(), Diagnostic> {
        let updates = self.field_updates.take();
        if updates.is_empty() {
            return Ok(());
        }
        for class in 0..classes.fields.len() {
            for field in 0..classes.fields[class].len() {
                if let Some(&ty) = updates.get(&(classes.field_owner(class, field), field)) {
                    classes.fields[class][field] = ty;
                }
            }
        }
        classes.validate_fields(graph)?;
        self.layout_changed();
        Ok(())
    }
}

impl Checker<'_> {
    pub(in crate::frontend) fn read_field_type(
        &self,
        class: usize,
        field: usize,
    ) -> Result<Type, String> {
        match self.classes.fields[class][field] {
            Type::Unrepresented => {
                let field = &self.classes.declarations.definitions[class].fields[field];
                Err(Failure::Pending {
                    dependency: Dependency::Field,
                    module: field.module,
                    range: field.ty.range(),
                })
            }
            ty => Ok(ty),
        }
    }

    pub(in crate::frontend) fn field_defining_store(
        &self,
        class: usize,
        field: usize,
        target: &ast::ExprAttribute,
    ) -> bool {
        let declaration = &self.classes.declarations.definitions[class].fields[field];
        declaration.module == self.module
            && matches!(declaration.ty, FieldType::InitialStore(range) if range == target.range())
            && self.classes.field_owner(class, field) == class
    }

    pub(in crate::frontend) fn field_store_type(
        &self,
        class: usize,
        field: usize,
        target: &ast::ExprAttribute,
        value: Type,
    ) -> Result<Type, String> {
        let current = self.classes.fields[class][field];
        let Some(inference) = self.inference else {
            return Ok(current);
        };
        if current == Type::JsonObject && matches!(value, documents::ANY | documents::MAP) {
            inference.document_field(self.classes, class, field);
            return Ok(documents::MAP);
        }
        if self.field_defining_store(class, field, target) {
            let ty = if matches!(value, Type::StrLiteral(_)) {
                Type::Str
            } else {
                value
            };
            // A None default can gain a payload when a caller supplies evidence.
            // No other store can change this layout.
            if (current == Type::Unrepresented
                || self
                    .types
                    .payload(ty)
                    .is_some_and(|inner| current == Type::None || current == inner))
                && native_field(self.types, ty)
            {
                inference
                    .field_updates
                    .borrow_mut()
                    .insert((class, field), ty);
                return Ok(ty);
            }
        }
        self.read_field_type(class, field)
    }
}

/// Internal temporaries (iterators, open scopes, callable captures, etc.) have
/// native IR types, but don't all support storage in an independently owned record.
fn native_field(types: &Types, root: Type) -> bool {
    let mut todo = vec![root];
    let mut seen = HashSet::new();
    while let Some(ty) = todo.pop() {
        match ty {
            Type::None
            | Type::Bool
            | Type::Int
            | Type::Float
            | Type::Str
            | Type::StrLiteral(_)
            | Type::Bytes
            | Type::ByteArray
            | Type::Class(_)
            | Type::Enum(_)
            | Type::IntEnum(_)
            | Type::StrEnum(_)
            | Type::ListInt => {}
            Type::List(_) | Type::Tuple(_) | Type::Dict(_) | Type::Set(_) | Type::Optional(_) => {
                if seen.insert(ty) {
                    todo.extend(types.children(ty));
                }
            }
            _ => return false,
        }
    }
    true
}
