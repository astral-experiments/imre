//! Single-probe arithmetic on exact integer dictionary values.
use super::*;

/// Return the new stored word and transfer any displaced integer to the caller.
unsafe fn update<K: ScalarKey>(
    table: &mut Table<K, usize>,
    word: usize,
    default: Option<usize>,
    right: &Int,
    operation: u32,
) -> Result<(usize, Option<Int>), Error> {
    // SAFETY: the native caller roots this key with the table's concrete kind.
    let key = unsafe { K::borrow(word) };
    let hash = key.try_hash().map_err(TableKeyError::into_error)?;
    let position = table
        .key_position(hash, &key)
        .map_err(TableKeyError::into_error)?;
    let old = position.map(|i| table.entries[i].as_ref().unwrap().value);
    let Some(left) = old.or(default) else {
        // SAFETY: the exact key stays rooted while the exception acquires it.
        return Err(Error::key(unsafe { WordKind::new(K::KIND).acquire(word) }));
    };
    // SAFETY: the table owns the previous integer and the caller roots the default.
    let left = unsafe { Int::borrow(left) };
    let sum = crate::integer_binary(&left, right, operation)?;
    if let Some(i) = position {
        table.entries[i].as_mut().unwrap().value = sum.0;
    } else {
        table.insert_absent(hash, (*key).clone(), sum.0)?;
    }
    Ok((sum.into_raw(), old.map(Int)))
}

unsafe fn accumulate(
    value: *const Object,
    key: usize,
    default: Option<usize>,
    right: usize,
    operation: u32,
) {
    // SAFETY: all arguments stay rooted and exact integer arithmetic cannot
    // reenter the dictionary. Release any displaced owner outside the borrow.
    let result = unsafe {
        let right = Int::borrow(right);
        object(value).0.with_mut(|storage| {
            let mapping = storage.dictionary_mut();
            // Only Counter supplies a default for an integer subscription.
            // An explicit dict.get default always overrides that policy.
            let default = default.or_else(|| matches!(mapping.missing, Missing::Zero).then(|| Int::small(0).unwrap().0));
            let (sum, previous) = table!(&mut mapping.tables, table => update(table, key, default, &right, operation))?;
            mapping.update_ascii_int(key, sum);
            if previous.is_none() {
                mapping.keys_changed();
            }
            Ok(previous)
        })
    };
    crate::finish(result.map(drop), ());
}

/// # Safety
/// The caller roots an integer-valued dictionary, its exact scalar key, and an
/// integer operand. Operation zero adds and operation one subtracts.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn imre_dict_accumulate_int(
    value: *const Object,
    key: usize,
    right: usize,
    operation: u32,
) {
    // SAFETY: the caller supplies the subscription operands above.
    unsafe { accumulate(value, key, None, right, operation) }
}

/// # Safety
/// Same contract as imre_dict_accumulate_int, with a rooted integer default.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn imre_dict_accumulate_default(
    value: *const Object,
    key: usize,
    default: usize,
    right: usize,
    operation: u32,
) {
    // SAFETY: the caller also roots the eagerly evaluated default.
    unsafe { accumulate(value, key, Some(default), right, operation) }
}
