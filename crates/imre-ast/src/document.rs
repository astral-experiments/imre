//! Native operations shared by document lowering and runtime dispatch.
//! Bump the version of the imre_document_v2 symbol when changing this ABI.

/// The opcode also selects the exact representation for each native argument and result.
#[derive(Clone, Copy, PartialEq, Eq)]
#[repr(u32)]
pub enum DocumentOp {
    Null,
    EmptyMap,
    EmptyList,
    FromStr,
    FromBool,
    FromInt,
    FromFloat,
    FromJson,
    WrapList,
    WrapMap,
    MapView,
    ListView,
    AsStr,
    RequireMap,
    RequireList,
    IsNull,
    IsMap,
    IsList,
    IsStr,
    Repr,
    Truth,
    ParseToml,
    DumpToml,
    UpdateMap,
    PopDefault,
    ReplaceItems,
    SetItem,
    WriteToml,
    BoxNullMap,
    FreezeMap,
    ParseTomllib,
}
