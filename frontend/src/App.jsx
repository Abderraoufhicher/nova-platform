
useEffect(() => {
  if (mode !== "verify" || !actionToken) return;

  let active = true;

  verifyEmail(actionToken)
    .then((result) => {
      if (!active) return;

      setNotice(result.message || t.verified);
      setError("");
      setMode("login");
      window.history.replaceState({}, "", "/");
    })
    .catch(() => {
      if (!active) return;

      setError(t.invalidLink);
      setMode("login");
      window.history.replaceState({}, "", "/");
    });

  return () => {
    active = false;
  };
}, [mode, actionToken]);
