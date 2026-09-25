export function reconstructCaller(current, edits) {
  let result = current;
  for (const edit of edits.slice().reverse()) {
    if (result.split(edit.new).length !== 2) throw Error("inverse is not unique");
    result = result.replace(edit.new, edit.old);
  }
  return result;
}
